from collections.abc import Callable

from helper.cad import Shape


def raises(make: Callable[[], object], fragment: str) -> None:
    try:
        make()
    except (ValueError, TypeError, AssertionError) as error:
        assert fragment in str(error), f'error should mention {fragment!r}, got {error}'
        return
    raise AssertionError(f'expected an error mentioning {fragment!r}')


def fused(shapes: list[Shape]) -> Shape:
    first, *rest = shapes
    return first.fuse(rest) if rest else first
