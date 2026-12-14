# -*- coding: utf-8 -*-
"""
/***************************************************************************
 DsgTools
                                 A QGIS plugin
 Brazilian Army Cartographic Production Tools
                              -------------------
        begin                : 2019-12-19
        git sha              : $Format:%H$
        copyright            : (C) 2019 by Philipe Borba - Cartographic Engineer @ Brazilian Army
        email                : borba.philipe@eb.mil.br
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""

import os
import shutil
import sys
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

from qgis.PyQt.QtWidgets import QMessageBox
from qgis.testing import start_app

start_app()

from DsgTools.core.NetworkTools.ExternalFilesHandler import (  # noqa: E402
    ExternalFileDownloadProcessor,
    ExternalFileHandlerConfig,
)
from DsgTools.core.DSGToolsProcessingAlgs.Algs.LayerManagementAlgs.spellChecker.datasets.ptBR import (  # noqa: E402
    PalavrasFileConfig,
    WordDatasetPtBRFileConfig,
)

QUESTION = "DsgTools.core.NetworkTools.ExternalFilesHandler.QMessageBox.question"


class ExternalFilesHandlerTest(unittest.TestCase):
    """Baixa de uma origem file:// local: o teste não depende de rede."""

    def setUp(self):
        self.tempDir = tempfile.mkdtemp()
        source = Path(self.tempDir, "origem.txt")
        source.write_text("conteúdo", encoding="utf-8")

        @dataclass
        class LocalFileConfig(ExternalFileHandlerConfig):
            url = source.as_uri()
            file_name = "baixado.txt"
            output_folder = os.path.join(self.tempDir, "destino")

        self.config = LocalFileConfig
        self.processor = ExternalFileDownloadProcessor()

    def tearDown(self):
        shutil.rmtree(self.tempDir, ignore_errors=True)

    def test_spellCheckerConfigs(self):
        for config in (WordDatasetPtBRFileConfig, PalavrasFileConfig):
            self.assertTrue(config.url.startswith("https://"))
            self.assertEqual(
                self.processor.getFullPath(config),
                os.path.join(config.output_folder, config.file_name),
            )

    def test_downloadWhenAccepted(self):
        self.assertFalse(self.processor.isFileDownloaded(self.config))
        with mock.patch(QUESTION, return_value=QMessageBox.StandardButton.Yes):
            self.assertEqual(self.processor.process([self.config]), 2)
        self.assertTrue(self.processor.isFileDownloaded(self.config))
        self.assertEqual(
            Path(self.processor.getFullPath(self.config)).read_text(encoding="utf-8"),
            "conteúdo",
        )

    def test_nothingDownloadedWhenDeclined(self):
        with mock.patch(QUESTION, return_value=QMessageBox.StandardButton.No):
            self.assertEqual(self.processor.process([self.config]), 0)
        self.assertFalse(self.processor.isFileDownloaded(self.config))

    def test_noPromptWhenAlreadyDownloaded(self):
        os.makedirs(self.config.output_folder)
        Path(self.processor.getFullPath(self.config)).write_text("x")
        with mock.patch(QUESTION) as question:
            self.assertEqual(self.processor.process([self.config]), 1)
        question.assert_not_called()


def run_all(filterString=None):
    """Default function that is called by the runner if nothing else is specified"""
    filterString = "test_" if filterString is None else filterString
    suite = unittest.TestSuite()
    suite.addTests(unittest.makeSuite(ExternalFilesHandlerTest, filterString))
    unittest.TextTestRunner(verbosity=3, stream=sys.stdout).run(suite)
