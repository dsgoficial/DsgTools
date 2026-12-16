# -*- coding: utf-8 -*-
"""
Algoritmos de gestão de camadas (LayerManagementAlgs): cada teste roda o
algoritmo sobre uma camada de GeoPackage temporário e confere o efeito na
camada (filtro, apelido, mapa de valores, valor padrão, campo de expressão,
campo de medida, edição travada).

As regras em JSON casam pelo nome da tabela (camadaNome), que só camadas com
tabela têm (PostGIS, versionada do SAP e OGR): por isso o GeoPackage, e não
camada de memória.
"""
import json
import os
import shutil
import tempfile
import unittest

from qgis.core import (
    QgsApplication,
    QgsCoordinateTransformContext,
    QgsFeature,
    QgsFields,
    QgsField,
    QgsGeometry,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
    QgsCoordinateReferenceSystem,
)
from qgis.PyQt.QtCore import QMetaType
from qgis.testing import start_app

start_app()

import processing  # noqa: E402
from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import (  # noqa: E402
    DSGToolsProcessingAlgorithmProvider,
)

TABELA = "camada_teste"


class TestLayerManagementAlgs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registro = QgsApplication.processingRegistry()
        cls.provider = registro.providerById("dsgtools")
        cls.criado_aqui = cls.provider is None
        if cls.criado_aqui:
            cls.provider = DSGToolsProcessingAlgorithmProvider()
            registro.addProvider(cls.provider)

    @classmethod
    def tearDownClass(cls):
        if cls.criado_aqui:
            QgsApplication.processingRegistry().removeProvider(cls.provider)

    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.camada = self.criarCamada("LineString")

    def tearDown(self):
        self.camada = None
        shutil.rmtree(self.pasta, ignore_errors=True)

    def criarCamada(self, geometria):
        """Linha de 10 m e linha de 3 m numa tabela camada_teste de GeoPackage."""
        campos = QgsFields()
        campos.append(QgsField("nome", QMetaType.Type.QString))
        campos.append(QgsField("tipo", QMetaType.Type.Int))
        caminho = os.path.join(self.pasta, "dados.gpkg")
        opcoes = QgsVectorFileWriter.SaveVectorOptions()
        opcoes.driverName = "GPKG"
        opcoes.layerName = TABELA
        escritor = QgsVectorFileWriter.create(
            caminho,
            campos,
            QgsWkbTypes.parseType(geometria),
            QgsCoordinateReferenceSystem("EPSG:31982"),
            QgsCoordinateTransformContext(),
            opcoes,
        )
        for nome, tipo, wkt in (
            ("longa", 1, "LineString (0 0, 10 0)"),
            ("curta", 2, "LineString (0 5, 3 5)"),
        ):
            feicao = QgsFeature(campos)
            feicao.setAttributes([nome, tipo])
            feicao.setGeometry(QgsGeometry.fromWkt(wkt))
            escritor.addFeature(feicao)
        del escritor
        camada = QgsVectorLayer("%s|layername=%s" % (caminho, TABELA), TABELA, "ogr")
        self.assertTrue(camada.isValid())
        return camada

    def rodar(self, alg, parametros):
        return processing.run("dsgtools:%s" % alg, parametros)

    def arquivoJson(self, conteudo):
        caminho = os.path.join(self.pasta, "regras.json")
        with open(caminho, "w", encoding="utf-8") as arquivo:
            json.dump(conteudo, arquivo)
        return caminho

    def indice(self, nome):
        return self.camada.fields().indexOf(nome)

    def test_filtro_substitui_e_combina(self):
        substituir, e_logico, ou_logico = 2, 0, 1
        self.rodar(
            "assignfiltertolayers",
            {
                "INPUT_LAYERS": [self.camada],
                "FILTER": '"tipo" = 1',
                "BEHAVIOR": substituir,
            },
        )
        self.assertEqual(self.camada.subsetString(), '"tipo" = 1')
        self.assertEqual(self.camada.featureCount(), 1)
        self.rodar(
            "assignfiltertolayers",
            {
                "INPUT_LAYERS": [self.camada],
                "FILTER": '"tipo" = 2',
                "BEHAVIOR": ou_logico,
            },
        )
        self.assertEqual(self.camada.subsetString(), '("tipo" = 1) OR ("tipo" = 2)')
        self.assertEqual(self.camada.featureCount(), 2)
        self.rodar(
            "assignfiltertolayers",
            {
                "INPUT_LAYERS": [self.camada],
                "FILTER": "\"nome\" = 'curta'",
                "BEHAVIOR": e_logico,
            },
        )
        self.assertEqual(self.camada.featureCount(), 1)

    def test_coluna_de_medida(self):
        self.rodar("assignmeasurecolumntolayers", {"INPUT_LAYERS": [self.camada]})
        comprimentos = sorted(f["length_otf"] for f in self.camada.getFeatures())
        self.assertEqual(comprimentos, [3.0, 10.0])

    def test_trava_edicao_das_colunas(self):
        self.rodar(
            "lockattributeediting",
            {"INPUT_LAYERS": [self.camada], "COLUMN_NAMES": "NOME"},
        )
        config = self.camada.editFormConfig()
        self.assertTrue(config.readOnly(self.indice("nome")))
        self.assertFalse(config.readOnly(self.indice("tipo")))

    def regraDeApelido(self):
        return [
            {
                "camadaNome": TABELA,
                "camadaApelido": "Trechos",
                "atributosApelido": [
                    {"nome": "fid", "alias": "Identificador"},
                    {"nome": "nome", "alias": "Nome do trecho"},
                ],
            }
        ]

    def test_apelidos_por_texto(self):
        self.rodar(
            "assignaliasestolayersalgorithm",
            {
                "INPUT_LAYERS": [self.camada],
                "FILE": ".json",
                "TEXT": json.dumps(self.regraDeApelido()),
            },
        )
        self.assertEqual(self.camada.name(), "Trechos")
        self.assertEqual(
            self.camada.attributeAlias(self.indice("nome")), "Nome do trecho"
        )
        # o campo de índice 0 também recebe o apelido
        self.assertEqual(self.indice("fid"), 0)
        self.assertEqual(self.camada.attributeAlias(0), "Identificador")

    def test_apelidos_por_arquivo(self):
        self.rodar(
            "assignaliasestolayersalgorithm",
            {
                "INPUT_LAYERS": [self.camada],
                "FILE": self.arquivoJson(self.regraDeApelido()),
                "TEXT": "[]",
            },
        )
        self.assertEqual(
            self.camada.attributeAlias(self.indice("nome")), "Nome do trecho"
        )

    def test_mapa_de_valores(self):
        mapa = {
            TABELA: [
                {"attribute": "tipo", "valueMap": {"Principal": 1, "Secundário": 2}}
            ]
        }
        self.rodar(
            "assignvaluemaptolayersalgorithm",
            {
                "INPUT_LAYERS": [self.camada],
                "VALUE_MAP_FILE": ".json",
                "VALUE_MAP": json.dumps(mapa),
            },
        )
        widget = self.camada.editorWidgetSetup(self.indice("tipo"))
        self.assertEqual(widget.type(), "ValueMap")
        self.assertEqual(widget.config()["map"], {"Principal": 1, "Secundário": 2})
        # o identificador fica só para leitura
        self.assertTrue(self.camada.editFormConfig().readOnly(self.indice("fid")))

    def test_mapa_de_valores_sem_mapa_recusa(self):
        with self.assertRaises(Exception) as erro:
            self.rodar(
                "assignvaluemaptolayersalgorithm",
                {
                    "INPUT_LAYERS": [self.camada],
                    "VALUE_MAP_FILE": ".json",
                    "VALUE_MAP": "{}",
                },
            )
        self.assertNotIn("Traceback", str(erro.exception))

    def regraDeValorPadrao(self):
        return [
            {
                "camadaNome": TABELA,
                "atributos": [{"nome": "nome", "valor": "sem nome"}],
            }
        ]

    def test_valor_padrao_por_texto_e_por_arquivo(self):
        for fonte in ("texto", "arquivo"):
            with self.subTest(fonte):
                self.camada = self.criarCamada("LineString")
                regra = self.regraDeValorPadrao()
                self.rodar(
                    "assigndefaultfieldvaluetolayersalgorithm",
                    {
                        "INPUT_LAYERS": [self.camada],
                        "FILE": self.arquivoJson(regra)
                        if fonte == "arquivo"
                        else ".json",
                        "TEXT": json.dumps(regra) if fonte == "texto" else "[]",
                    },
                )
                definicao = self.camada.defaultValueDefinition(self.indice("nome"))
                self.assertEqual(definicao.expression(), "'sem nome'")

    def regraDeExpressao(self):
        return [
            {
                "camadaNome": TABELA,
                "atributos": [
                    {"nome": "rotulo", "valor": 'upper("nome")'},
                    # campo que já existe não vira expressão
                    {"nome": "nome", "valor": "'ignorado'"},
                ],
            }
        ]

    def test_campo_de_expressao_por_texto_e_por_arquivo(self):
        for fonte in ("texto", "arquivo"):
            with self.subTest(fonte):
                self.camada = self.criarCamada("LineString")
                regra = self.regraDeExpressao()
                self.rodar(
                    "assignexpressionfieldtolayersalgorithm",
                    {
                        "INPUT_LAYERS": [self.camada],
                        "FILE": self.arquivoJson(regra)
                        if fonte == "arquivo"
                        else ".json",
                        "TEXT": json.dumps(regra) if fonte == "texto" else "[]",
                    },
                )
                self.assertEqual(
                    sorted(f["rotulo"] for f in self.camada.getFeatures()),
                    ["CURTA", "LONGA"],
                )
                self.assertEqual(
                    sorted(f["nome"] for f in self.camada.getFeatures()),
                    ["curta", "longa"],
                )


if __name__ == "__main__":
    unittest.main()
