"""A part built from shape operations; the assembly holds it as one fixed solid with no feature tree."""

from abc import ABC

from framework import In, Part, override
from helper.cad import Document, DocumentObject, Shape
from helper.finish import finish


class SolidPart(Part[In], ABC):
    @staticmethod
    def base() -> Shape:
        """The complete form: every solid, hole, pocket and counterbore. `features` round it afterwards."""
        raise NotImplementedError('override base(), or override shape() instead')

    @classmethod
    @override
    def shape(cls, inp: In) -> Shape:
        """Default: finish(base(), features). Override for parts that need the input or a different build."""
        return finish(cls.base(), cls.features)

    @classmethod
    @override
    def add_to(cls, doc: Document, name: str, inp: In) -> DocumentObject:
        obj = doc.addObject('Part::Feature', name)
        obj.Shape = cls.shape(inp)
        return obj
