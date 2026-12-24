import pytest

import registry
from registry import Registry


def test_plugins_are_per_instance():
    first = Registry()
    first.register("a", lambda: 1)
    assert list(Registry().names()) == []


def test_hooks_are_per_instance():
    first = Registry()
    first.add_hook(lambda name: None)
    assert Registry().hooks == []


def test_caller_hook_list_is_not_modified():
    given = []
    Registry(hooks=given).add_hook(lambda name: None)
    assert given == []


def test_tags_are_per_instance():
    Registry().tag("x")
    assert Registry().options["tags"] == []
    assert registry.DEFAULTS["tags"] == []


def test_caller_options_are_not_modified():
    options = {"tags": ["mine"]}
    Registry(options).tag("x")
    assert options == {"tags": ["mine"]}


def test_replaced_plugin_is_used():
    reg = Registry()
    reg.register("a", lambda: 1)
    assert reg.call("a") == 1
    reg.register("a", lambda: 2)
    assert reg.call("a") == 2


def test_names_are_sorted():
    reg = Registry()
    for name in ("pear", "apple", "fig", "kiwi", "date", "lime"):
        reg.register(name, print)
    assert list(reg.names()) == ["apple", "date", "fig", "kiwi", "lime", "pear"]


def test_missing_plugin_raises_key_error():
    with pytest.raises(KeyError):
        Registry().resolve("nope")
