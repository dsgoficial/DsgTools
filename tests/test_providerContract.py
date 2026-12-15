# -*- coding: utf-8 -*-
"""
Contrato de todos os algoritmos do provider dsgtools.

Roda sobre provider.algorithms(), então cobre cada algoritmo registrado sem
precisar de dado de teste: pega import quebrado, enum do Qt6 sem qualificar,
parâmetro mal declarado e metadado que lança exceção. O comportamento de cada
algoritmo fica nos testes próprios (test_ValidationAlgorithms e outros).
"""
import ast
import re
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from qgis.core import QgsApplication, QgsProcessingAlgorithm
from qgis.testing import start_app

start_app()

from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import (  # noqa: E402
    DSGToolsProcessingAlgorithmProvider,
)

PASTA_ALGS = (
    Path(__file__).resolve().parent.parent
    / "DsgTools"
    / "core"
    / "DSGToolsProcessingAlgs"
    / "Algs"
)

# ids fora do padrão de minúsculas que já estão em modelos e fluxos de usuários:
# renomear quebraria quem os chama. Não acrescentar nomes novos aqui.
NOMES_LEGADOS = {
    "AssignCustomFormAndFormatRulesToLayersAlgorithm",
    "LoadNonSpatialLayersFromPostgreSQLAlgorithm",
    "exportToMemoryLayer",
}

# algoritmos com arquivo em Algs/ e registro comentado no provider, por estarem
# em desenvolvimento
EM_DESENVOLVIMENTO = {
    "generalizeroundaboutsalgorithm",  # 3edf8c29, 2024-10-29
}


def nomesDeclaradosNasFontes():
    """
    name() de cada classe em Algs/ que devolve um texto fixo, lido pelo AST,
    sem importar os módulos: o que não está registrado no provider não é
    importado por ninguém.
    """
    nomes = {}
    for arquivo in PASTA_ALGS.rglob("*.py"):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        for classe in (n for n in arvore.body if isinstance(n, ast.ClassDef)):
            for metodo in classe.body:
                if not (isinstance(metodo, ast.FunctionDef) and metodo.name == "name"):
                    continue
                retornos = [
                    n.value.value
                    for n in ast.walk(metodo)
                    if isinstance(n, ast.Return)
                    and isinstance(n.value, ast.Constant)
                    and isinstance(n.value.value, str)
                ]
                if retornos:
                    nomes[retornos[0]] = "%s:%s" % (
                        arquivo.relative_to(PASTA_ALGS),
                        classe.name,
                    )
    return nomes


class TestProviderContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # O run_local.py já registra o provider; só cria um se rodar avulso.
        registro = QgsApplication.processingRegistry()
        cls.provider = registro.providerById("dsgtools")
        cls.criado_aqui = cls.provider is None
        if cls.criado_aqui:
            cls.provider = DSGToolsProcessingAlgorithmProvider()
            registro.addProvider(cls.provider)
        cls.algs = cls.provider.algorithms()

    @classmethod
    def tearDownClass(cls):
        if cls.criado_aqui:
            QgsApplication.processingRegistry().removeProvider(cls.provider)

    def test_provider_carrega_algoritmos(self):
        self.assertGreater(len(self.algs), 150)

    def test_todo_algoritmo_das_fontes_esta_registrado(self):
        registrados = {a.name() for a in self.algs}
        fora = {
            nome: origem
            for nome, origem in nomesDeclaradosNasFontes().items()
            if nome not in registrados and nome not in EM_DESENVOLVIMENTO
        }
        self.assertEqual(
            fora,
            {},
            "algoritmo em Algs/ que o provider não registra: registre ou apague",
        )

    def test_nomes_unicos_e_no_padrao(self):
        repetidos = [
            n for n, c in Counter(a.name() for a in self.algs).items() if c > 1
        ]
        self.assertEqual(repetidos, [])
        fora = sorted(
            a.name()
            for a in self.algs
            if not re.fullmatch(r"[a-z0-9_]+", a.name())
            and a.name() not in NOMES_LEGADOS
        )
        self.assertEqual(fora, [], "o id do algoritmo deve ser minúsculo")

    def test_metadados_preenchidos(self):
        vazios = []
        for alg in self.algs:
            for atributo in ("displayName", "group", "groupId"):
                valor = getattr(alg, atributo)()
                if not valor or not valor.strip():
                    vazios.append("%s.%s" % (alg.name(), atributo))
        self.assertEqual(vazios, [])

    def test_metadados_sem_excecao(self):
        erros = []
        for alg in self.algs:
            for atributo in (
                "shortHelpString",
                "helpUrl",
                "shortDescription",
                "tags",
                "icon",
                "flags",
            ):
                try:
                    getattr(alg, atributo)()
                except Exception as e:  # noqa: BLE001
                    erros.append("%s.%s: %s" % (alg.name(), atributo, e))
        self.assertEqual(erros, [])

    def test_nome_de_exibicao_unico_no_grupo(self):
        contagem = Counter((a.groupId(), a.displayName()) for a in self.algs)
        self.assertEqual([k for k, c in contagem.items() if c > 1], [])

    def test_groupid_tem_um_so_nome_de_grupo(self):
        grupos = defaultdict(set)
        for alg in self.algs:
            grupos[alg.groupId()].add(alg.group())
        self.assertEqual({k: v for k, v in grupos.items() if len(v) > 1}, {})

    def test_create_devolve_instancia_equivalente(self):
        # create() chama createInstance() e initAlgorithm(): é o caminho do
        # modelador, do lote e do processing.run
        erros = []
        for alg in self.algs:
            try:
                novo = alg.create({})
            except Exception as e:  # noqa: BLE001
                erros.append("%s: %s" % (alg.name(), e))
                continue
            if (
                not isinstance(novo, QgsProcessingAlgorithm)
                or novo.name() != alg.name()
            ):
                erros.append("%s: createInstance devolve outro algoritmo" % alg.name())
                continue
            esperado = [d.name() for d in alg.parameterDefinitions()]
            obtido = [d.name() for d in novo.parameterDefinitions()]
            if esperado != obtido:
                erros.append("%s: parâmetros %s != %s" % (alg.name(), obtido, esperado))
        self.assertEqual(erros, [])

    def test_parametros_com_nome_e_descricao(self):
        erros = []
        for alg in self.algs:
            nomes = [d.name() for d in alg.parameterDefinitions()]
            repetidos = [n for n, c in Counter(nomes).items() if c > 1]
            if repetidos:
                erros.append("%s: parâmetro repetido %s" % (alg.name(), repetidos))
            for definicao in alg.parameterDefinitions():
                if not definicao.name():
                    erros.append("%s: parâmetro sem nome" % alg.name())
                elif not definicao.description():
                    erros.append("%s.%s sem descrição" % (alg.name(), definicao.name()))
        self.assertEqual(erros, [])

    def test_checkValueIsAcceptable_devolve_bool(self):
        # devolver None num parâmetro Python faz o SIP abortar o QGIS (já
        # derrubou o loadtrackeralgorithm). Chamado pelo Python não passa pelo
        # SIP, então basta conferir o tipo aqui
        erros = []
        for alg in self.algs:
            for definicao in alg.parameterDefinitions():
                for valor in (None, "", "x"):
                    try:
                        r = definicao.checkValueIsAcceptable(valor)
                    except Exception as e:  # noqa: BLE001
                        erros.append(
                            "%s.%s(%r): %s" % (alg.name(), definicao.name(), valor, e)
                        )
                        continue
                    if not isinstance(r, bool):
                        erros.append(
                            "%s.%s(%r) devolveu %r"
                            % (alg.name(), definicao.name(), valor, r)
                        )
        self.assertEqual(erros, [])

    def test_saidas_declaradas_tem_nome(self):
        erros = [
            "%s: saída sem nome" % alg.name()
            for alg in self.algs
            for saida in alg.outputDefinitions()
            if not saida.name()
        ]
        self.assertEqual(erros, [])


if __name__ == "__main__":
    unittest.main()
