"""A part modelled as a PartDesign Body, so the assembly document keeps its editable feature tree."""

from abc import ABC, abstractmethod
from typing import cast

import FreeCAD as App

from framework import In, Part, override
from helper import partdesign as pd
from helper.cad import Body, Document, DocumentObject, Shape, Sketch
from helper.finish import Chamfer, Fillet, edges


class BodyPart(Part[In], ABC):
    @staticmethod
    @abstractmethod
    def form(doc: Document, inp: In) -> Body:
        """The complete form as a Body: pads, pockets and holes. `features` are added after it."""

    @classmethod
    def body(cls, doc: Document, inp: In) -> Body:
        owner = cls.form(doc, inp)
        for feature in cls.features:
            match feature:
                case Fillet(where, radius):
                    obj = pd.dressup(owner, 'Fillet', 'Fillet', radius, lambda s, w=where: edges(s, w))
                case Chamfer(where, size):
                    obj = pd.dressup(owner, 'Chamfer', 'Chamfer', size, lambda s, w=where: edges(s, w))
            obj.Label = feature.where.name
        for item in owner.Group:
            if item.TypeId == 'Sketcher::SketchObject':
                pd.check_constrained(cast(Sketch, item))
        return owner

    @classmethod
    @override
    def shape(cls, inp: In) -> Shape:
        doc = cast(Document, App.newDocument(f'scratch_{cls.name}'))
        try:
            return cls.body(doc, inp).Shape.copy()
        finally:
            App.closeDocument(doc.Name)

    @classmethod
    @override
    def add_to(cls, doc: Document, name: str, inp: In) -> DocumentObject:
        return cls.body(doc, inp)
