import pytest

from espdr import board


def test_kind_of_build_flags():
    assert board.kind_of(None) is None
    assert board.kind_of(1) == board.RX
    assert board.kind_of(3) == board.TX


def test_ensure_returns_the_port_when_the_right_firmware_runs(monkeypatch):
    monkeypatch.setattr(board, "native_ports", lambda: ["/dev/ttyACM1"])
    monkeypatch.setattr(board, "probe", lambda port, timeout=1.5: 3)
    monkeypatch.setattr(board, "load_ram", lambda *a, **k: pytest.fail("must not load"))
    assert board.ensure(board.TX) == "/dev/ttyACM1"


def test_ensure_loads_when_another_firmware_runs(monkeypatch):
    state = {"flags": 1, "loaded": 0}
    monkeypatch.setattr(board, "native_ports", lambda: ["/dev/ttyACM1"])
    monkeypatch.setattr(board, "probe", lambda port, timeout=1.5: state["flags"])

    def fake_load(kind, **k):
        state["flags"], state["loaded"] = (3 if kind == board.TX else 1), state["loaded"] + 1
        return "/dev/ttyACM1"
    monkeypatch.setattr(board, "load_ram", fake_load)
    assert board.ensure(board.TX, log=lambda m: None) == "/dev/ttyACM1"
    assert state["loaded"] == 1


def test_ensure_with_no_load_explains_what_is_wrong(monkeypatch):
    monkeypatch.setattr(board, "native_ports", lambda: ["/dev/ttyACM1"])
    monkeypatch.setattr(board, "probe", lambda port, timeout=1.5: 1)
    with pytest.raises(board.BoardError, match="receiver firmware is running, not the transmitter"):
        board.ensure(board.TX, load="never")
    monkeypatch.setattr(board, "native_ports", lambda: [])
    with pytest.raises(board.BoardError, match="no native USB port"):
        board.ensure(board.RX, load="never")


def test_load_without_a_bridge_says_how_to_continue(monkeypatch):
    monkeypatch.setattr(board, "bridge_ports", lambda: [])
    monkeypatch.setattr(board, "image_path", lambda kind, override=None: "x.bin")
    with pytest.raises(board.BoardError, match="UART"):
        board.load_ram(board.RX)


def test_several_bridges_need_a_choice(monkeypatch):
    monkeypatch.setattr(board, "bridge_ports", lambda: ["/dev/ttyUSB0", "/dev/ttyUSB1"])
    with pytest.raises(board.BoardError, match="--bridge-port"):
        board.find_bridge()


@pytest.mark.parametrize("kind", [board.RX, board.TX])
@pytest.mark.parametrize("mode", ["--no-load", "--reload"])
def test_cli_uses_one_native_open(monkeypatch, kind, mode):
    """Windows can stop responding on the second open, even after a successful RAM load."""
    from unittest.mock import Mock
    from espdr import cli_rx, cli_tx, nb

    link = Mock()
    link._response.side_effect = [(0, nb.FIRMWARE_ID), (0, 3 if kind == board.TX else 1)]
    opened = Mock(return_value=link)
    monkeypatch.setattr(nb, "open_link", opened)
    loader = Mock()
    monkeypatch.setattr(board, "_esptool", loader)
    monkeypatch.setattr(board, "image_path", lambda *args: "test.bin")
    monkeypatch.setattr(board, "_wait_native", lambda: "COM11")
    args = [mode, "--port", "COM11", "--bridge-port", "COM23"]

    def check(active):
        assert active is link
        link.ser.close.assert_not_called()

    if kind == board.RX:
        def bridge(open_link, *args, **kwargs):
            check(open_link())
            return Mock(address=("localhost", 1234))

        monkeypatch.setattr(nb, "check_firmware", check)
        monkeypatch.setattr(cli_rx.rtltcp, "Bridge", bridge)
        assert cli_rx.main(args) == 0
    else:
        monkeypatch.setattr(cli_tx, "_licence_accepted", lambda: True)
        monkeypatch.setattr(cli_tx.txlink, "Session", check)
        monkeypatch.setattr(cli_tx, "_transmit", lambda *args: ({"reason": 0}, False))
        assert cli_tx.main(args + ["-f", "2350", "--test-tone", "1000"]) == 0

    opened.assert_called_once_with("COM11")
    link.ser.close.assert_called_once_with()
    if mode == "--reload":
        loader.assert_called_once()
        assert loader.call_args.args[0][-4:] == ["no-reset", "--no-stub", "load-ram", "test.bin"]
    else:
        loader.assert_not_called()


def test_wrong_image_closed_before_reload(monkeypatch):
    from unittest.mock import Mock
    from espdr import nb

    wrong, right = Mock(), Mock()
    wrong._response.side_effect = [(0, nb.FIRMWARE_ID), (0, 1)]
    right._response.side_effect = [(0, nb.FIRMWARE_ID), (0, 3)]
    monkeypatch.setattr(nb, "open_link", Mock(side_effect=[wrong, right]))

    def reload(*args, **kwargs):
        wrong.ser.close.assert_called_once_with()
        return "COM12"

    monkeypatch.setattr(board, "load_ram", reload)
    assert board.ensure(board.TX, port="COM11", keep_link=True) == ("COM12", right)
    right.ser.close.assert_not_called()


def test_timeout_closes_probe_link(monkeypatch):
    from unittest.mock import Mock
    from espdr import nb

    link = Mock()
    link._response.side_effect = nb.ProtocolError("timeout")
    monkeypatch.setattr(nb, "open_link", lambda port: link)
    with pytest.raises(board.BoardError, match="does not answer"):
        board.ensure(board.TX, port="COM11", load="never", keep_link=True)
    link.ser.close.assert_called_once_with()
