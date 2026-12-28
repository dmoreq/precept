from registry import Registry


def test_register_and_call():
    reg = Registry()
    reg.register("double", lambda x: x * 2)
    assert reg.call("double", 4) == 8


def test_hook_sees_the_plugin_name():
    seen = []
    reg = Registry()
    reg.add_hook(seen.append)
    reg.register("noop", lambda: None)
    reg.call("noop")
    assert seen == ["noop"]


def test_new_registry_is_empty():
    assert list(Registry().names()) == []
