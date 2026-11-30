"""Citation text, export metadata, and the default export CRS.

Metashape is proprietary, so these tests stub the module and check the
values the script would pass to the API.
"""

import contextlib
import io
import os
import sys
import tempfile
import types
import unittest


def _install_metashape_stub():
    metashape = types.ModuleType("Metashape")

    class ImageCompression:
        TiffCompressionLZW = "LZW"
        TiffCompressionJPEG = "JPEG"

        def __init__(self):
            self.tiff_big = False
            self.tiff_tiled = False
            self.tiff_compression = None
            self.jpeg_quality = None

    class CoordinateSystem:
        def __init__(self, code):
            self.code = code

    class OrthoProjection:
        def __init__(self):
            self.crs = None

    class Chunk:
        pass

    class Document:
        pass

    metashape.ImageCompression = ImageCompression
    metashape.CoordinateSystem = CoordinateSystem
    metashape.OrthoProjection = OrthoProjection
    metashape.Document = Document
    metashape.Chunk = Chunk
    metashape.CrossTarget = "cross"
    metashape.MildFiltering = "mild"
    metashape.PointCloudData = "point-cloud"
    metashape.ElevationData = "elevation"
    metashape.OrthomosaicData = "orthomosaic"
    metashape.TiffCompressionLZW = "legacy-LZW"
    metashape.TiffCompressionJPEG = "legacy-JPEG"
    return metashape


sys.modules.setdefault("Metashape", _install_metashape_stub())

import metashape_rgb  # noqa: E402


class CitationTests(unittest.TestCase):
    def test_ready_made_sentence_and_version(self):
        self.assertEqual(
            metashape_rgb.CITATION_SENTENCE,
            "Orthomosaics were processed with metashape-uav-orthomosaic (Landivar Scott, 2026).",
        )
        self.assertEqual(metashape_rgb.VERSION, "1.0.0")
        self.assertEqual(metashape_rgb.DEFAULT_EXPORT_EPSG, 32614)
        self.assertEqual(metashape_rgb.PROJECT_EPSG, 4326)
        self.assertIn("Jose Luis Landivar Scott", metashape_rgb.COPYRIGHT_NOTICE)
        self.assertIn("Texas A&M AgriLife Research", metashape_rgb.about_text())
        self.assertIn(metashape_rgb.CITATION_SENTENCE, metashape_rgb.about_text())
        self.assertIn(metashape_rgb.CITATION_SENTENCE, metashape_rgb.GUI_CITE_LINE)

    def test_terminal_lines(self):
        buffer = io.StringIO()
        stdout = sys.stdout
        sys.stdout = buffer
        try:
            metashape_rgb.print_how_to_cite()
        finally:
            sys.stdout = stdout
        text = buffer.getvalue()
        self.assertIn("metashape-uav-orthomosaic 1.0.0", text)
        self.assertIn("How to cite: " + metashape_rgb.CITATION_SENTENCE, text)

    def test_export_epsg_default_and_cli(self):
        self.assertEqual(metashape_rgb.parse_export_epsg([]), (32614, False))
        self.assertEqual(
            metashape_rgb.parse_export_epsg(["--export-epsg", "32615"]),
            (32615, True),
        )
        self.assertEqual(
            metashape_rgb.parse_export_epsg(["--export-epsg", "EPSG:32613"]),
            (32613, True),
        )
        self.assertEqual(
            metashape_rgb.parse_export_epsg(["--export-epsg", "EPSG::32616"]),
            (32616, True),
        )
        # Metashape's script runner may append its own flags.
        self.assertEqual(
            metashape_rgb.parse_export_epsg(["--export-epsg", "32614", "--metashape-extra"]),
            (32614, True),
        )
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                metashape_rgb.parse_export_epsg(["--export-epsg", "nope"])
            with self.assertRaises(SystemExit):
                metashape_rgb.parse_export_epsg(["--export-epsg", "0"])

    def test_geotiff_metadata_keeps_original_tiff_keywords(self):
        citation = metashape_rgb.embedded_citation()
        dsm = metashape_rgb.raster_export_kwargs(
            path="plot_dsm.tif",
            source_data="elevation",
            product_label="plot DSM",
            tiff_compression_name="TiffCompressionLZW",
        )
        self.assertEqual(dsm["image_description"], citation)
        self.assertEqual(dsm["description"], citation)
        self.assertIn("Landivar Scott, 2026", dsm["title"])
        self.assertIn("plot DSM", dsm["title"])
        self.assertNotIn("save_alpha", dsm)
        self.assertNotIn("image_compression", dsm)
        self.assertTrue(dsm["tiff_big"])
        self.assertTrue(dsm["tiff_tiled"])
        # The stub defines the 1.x enum on Metashape itself, which the script prefers.
        self.assertEqual(dsm["tiff_compression"], "legacy-LZW")

        mosaic = metashape_rgb.raster_export_kwargs(
            path="plot_mosaic.tif",
            source_data="orthomosaic",
            product_label="plot orthomosaic",
            tiff_compression_name="TiffCompressionJPEG",
            jpeg_quality=90,
            save_alpha=True,
        )
        self.assertEqual(mosaic["image_description"], citation)
        self.assertTrue(mosaic["save_alpha"])
        self.assertEqual(mosaic["jpeg_quality"], 90)
        self.assertEqual(mosaic["tiff_compression"], "legacy-JPEG")
        self.assertTrue(mosaic["tiff_big"])
        self.assertTrue(mosaic["tiff_tiled"])

    def test_export_raster_keeps_keywords_when_the_api_accepts_them(self):
        kwargs = metashape_rgb.raster_export_kwargs(
            path="plot_dsm.tif",
            source_data="elevation",
            product_label="plot DSM",
            tiff_compression_name="TiffCompressionLZW",
        )

        class Raster:
            def __init__(self):
                self.calls = []

            def exportRaster(self, **called):
                self.calls.append(called)

        chunk = Raster()
        metashape_rgb.export_raster(chunk, **kwargs)
        self.assertEqual(chunk.calls, [kwargs])

    def test_export_raster_folds_tiff_options_on_metashape_2(self):
        citation = metashape_rgb.embedded_citation()
        kwargs = metashape_rgb.raster_export_kwargs(
            path="plot_mosaic.tif",
            source_data="orthomosaic",
            product_label="plot orthomosaic",
            tiff_compression_name="TiffCompressionJPEG",
            jpeg_quality=90,
            save_alpha=True,
        )

        class Raster:
            def __init__(self):
                self.calls = []

            def exportRaster(self, **called):
                for key in metashape_rgb.TIFF_OPTION_KEYS:
                    if key in called:
                        raise TypeError(
                            f"exportRaster() got an unexpected keyword argument '{key}'"
                        )
                self.calls.append(called)

        chunk = Raster()
        metashape_rgb.export_raster(chunk, **kwargs)
        self.assertEqual(len(chunk.calls), 1)
        called = chunk.calls[0]
        self.assertEqual(called["image_description"], citation)
        self.assertEqual(called["description"], citation)
        self.assertTrue(called["save_alpha"])
        for key in metashape_rgb.TIFF_OPTION_KEYS:
            self.assertNotIn(key, called)
        compression = called["image_compression"]
        self.assertTrue(compression.tiff_big)
        self.assertTrue(compression.tiff_tiled)
        self.assertEqual(compression.jpeg_quality, 90)
        self.assertEqual(compression.tiff_compression, "legacy-JPEG")

    def test_nested_codec_when_only_image_compression_has_the_enum(self):
        metashape = sys.modules["Metashape"]
        saved_lzw = metashape.TiffCompressionLZW
        del metashape.TiffCompressionLZW
        try:
            self.assertEqual(
                metashape_rgb.tiff_compression_value("TiffCompressionLZW"),
                "LZW",
            )
        finally:
            metashape.TiffCompressionLZW = saved_lzw

    def test_pdf_report_includes_citation_and_falls_back(self):
        citation = metashape_rgb.embedded_citation()

        class Report:
            def __init__(self, accept_user_settings):
                self.accept_user_settings = accept_user_settings
                self.calls = []

            def exportReport(self, path, **kwargs):
                if not self.accept_user_settings and "user_settings" in kwargs:
                    raise TypeError("unexpected keyword argument 'user_settings'")
                self.calls.append((path, kwargs))

        modern = Report(True)
        metashape_rgb.export_report(modern, "field_report.pdf", "field")
        self.assertEqual(len(modern.calls), 1)
        path, kwargs = modern.calls[0]
        self.assertEqual(path, "field_report.pdf")
        self.assertEqual(kwargs["description"], citation)
        self.assertIn("field report", kwargs["title"])
        self.assertIn("Landivar Scott, 2026", kwargs["title"])
        settings = dict(kwargs["user_settings"])
        self.assertEqual(settings["How to cite"], metashape_rgb.CITATION_SENTENCE)
        self.assertIn("Jose Luis Landivar Scott", settings["Author"])

        legacy = Report(False)
        metashape_rgb.export_report(legacy, "field_report.pdf", "field")
        self.assertEqual(len(legacy.calls), 1)
        self.assertNotIn("user_settings", legacy.calls[0][1])
        self.assertEqual(legacy.calls[0][1]["description"], citation)

        class Broken(Report):
            def exportReport(self, path, **kwargs):
                raise TypeError("bad raster value")

        with self.assertRaises(TypeError):
            metashape_rgb.export_report(Broken(False), "field_report.pdf", "field")

    def test_citation_cff_and_license_match_the_script(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
        with open(os.path.join(root, "CITATION.cff"), encoding="utf-8") as handle:
            citation = handle.read()
        self.assertIn("cff-version: 1.2.0", citation)
        self.assertIn("title: metashape-uav-orthomosaic", citation)
        self.assertIn(f"version: {metashape_rgb.VERSION}", citation)
        self.assertIn("family-names: Landivar Scott", citation)
        self.assertIn("given-names: Jose Luis", citation)
        self.assertIn("affiliation: Texas A&M AgriLife Research", citation)
        self.assertIn("license: MIT", citation)
        self.assertIn('date-released: "2026-11-30"', citation)
        self.assertIn("10.5281/zenodo.XXXXXXX", citation)
        self.assertIn(metashape_rgb.CITATION_SENTENCE, citation)
        with open(os.path.join(root, "LICENSE"), encoding="utf-8") as handle:
            license_text = handle.read()
        self.assertIn("Copyright (c) 2026 Jose Luis Landivar Scott", license_text)
        self.assertNotIn("Jose L. Landivar", license_text)

    def test_citation_sidecar_mentions_copyright_gap(self):
        text = metashape_rgb.citation_sidecar_text("field", 32614)
        self.assertIn(metashape_rgb.CITATION_SENTENCE, text)
        self.assertIn("TIFFTAG_COPYRIGHT", text)
        self.assertIn("does not write CSV", text)
        self.assertIn("EPSG:32614", text)
        self.assertIn("Jose Luis Landivar Scott", text)
        self.assertTrue(text.endswith("\n"))

        with tempfile.TemporaryDirectory() as directory:
            path = metashape_rgb.write_citation_sidecar(directory, "field", 32615)
            self.assertEqual(os.path.basename(path), "field_citation.txt")
            with open(path, encoding="utf-8") as handle:
                written = handle.read()
        self.assertIn("EPSG:32615", written)


if __name__ == "__main__":
    unittest.main()
