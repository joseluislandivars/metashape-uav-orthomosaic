"""UAV RGB orthomosaic, DSM, and PDF report for Agisoft Metashape Professional.

How to cite:
    Orthomosaics were processed with metashape-uav-orthomosaic (Landivar Scott, 2026).

Jose Luis Landivar Scott, Texas A&M AgriLife Research.
Use in a publication, poster, or presentation requires citation or acknowledgment.
"""

import argparse
import os

import Metashape

# Keep in sync with the version field in CITATION.cff.
VERSION = "1.0.0"
SOFTWARE_NAME = "metashape-uav-orthomosaic"
AUTHOR = "Jose Luis Landivar Scott"
AFFILIATION = "Texas A&M AgriLife Research"
YEAR = 2026
REPOSITORY_URL = "https://github.com/joseluislandivars/metashape-uav-orthomosaic"
# Export projection for the DSM and orthomosaic. Cameras and markers stay in WGS 84.
DEFAULT_EXPORT_EPSG = 32614
PROJECT_EPSG = 4326

CITATION_SENTENCE = (
    "Orthomosaics were processed with metashape-uav-orthomosaic (Landivar Scott, 2026)."
)
COPYRIGHT_NOTICE = (
    "Copyright (c) 2026 Jose Luis Landivar Scott, Texas A&M AgriLife Research. "
    "MIT License."
)
GUI_CITE_LINE = f"How to cite: {CITATION_SENTENCE}"


def embedded_citation():
    """Citation string stored in GeoTIFF and PDF metadata."""
    return f"{CITATION_SENTENCE} {COPYRIGHT_NOTICE}"


def export_title(product_label):
    return f"{product_label} - {SOFTWARE_NAME} (Landivar Scott, {YEAR})"


def about_text():
    return (
        f"{SOFTWARE_NAME} {VERSION}\n"
        f"{AUTHOR}, {AFFILIATION}\n\n"
        f"How to cite:\n{CITATION_SENTENCE}\n\n"
        "Use in a publication, poster, or presentation requires "
        "citation or acknowledgment."
    )


def print_how_to_cite():
    print(f"{SOFTWARE_NAME} {VERSION}")
    print(GUI_CITE_LINE)


def parse_epsg_token(value):
    """Return a positive EPSG integer, or None when the token is not one."""
    text = str(value).strip()
    upper = text.upper()
    if upper.startswith("EPSG::"):
        text = text.split("::", 1)[1].strip()
    elif upper.startswith("EPSG:"):
        text = text.split(":", 1)[1].strip()
    if not text.isdigit() or int(text) <= 0:
        return None
    return int(text)


def parse_export_epsg(argv=None):
    """Read --export-epsg. Returns (code, from_cli).

    Unknown arguments are ignored so Metashape's Run Script launcher can
    pass its own options through.
    """
    parser = argparse.ArgumentParser(
        prog="metashape_rgb.py",
        description=(
            "Build a UAV RGB orthomosaic, DSM, and PDF report "
            "with Agisoft Metashape Professional."
        ),
        epilog=GUI_CITE_LINE,
    )
    parser.add_argument(
        "--export-epsg",
        default=None,
        help=(
            "EPSG code for the DSM and orthomosaic "
            f"(default: {DEFAULT_EXPORT_EPSG}, UTM zone 14N). "
            "Example: --export-epsg 32615"
        ),
    )
    args, _unknown = parser.parse_known_args(argv)
    if args.export_epsg is None:
        return DEFAULT_EXPORT_EPSG, False
    code = parse_epsg_token(args.export_epsg)
    if code is None:
        parser.error(
            f"--export-epsg must be a positive EPSG code, got {args.export_epsg!r}"
        )
    return code, True


# Keywords the original script passed to exportRaster. Metashape 2.x moved
# them onto ImageCompression; export_raster folds them only if a build rejects them.
TIFF_OPTION_KEYS = ("tiff_big", "tiff_tiled", "tiff_compression", "jpeg_quality")


def _unexpected_keyword(exc):
    message = str(exc)
    if "unexpected keyword argument" not in message:
        return None
    name = message.rsplit("unexpected keyword argument ", 1)[-1].strip()
    return name.strip("'\"")


def tiff_compression_value(name):
    """Resolve TiffCompressionLZW / TiffCompressionJPEG on 1.x and 2.x."""
    if hasattr(Metashape, name):
        return getattr(Metashape, name)
    image_compression = getattr(Metashape, "ImageCompression", None)
    if image_compression is not None and hasattr(image_compression, name):
        return getattr(image_compression, name)
    raise AttributeError(f"Metashape has no TIFF compression named {name}")


def raster_export_kwargs(
    path,
    source_data,
    product_label,
    tiff_compression_name,
    jpeg_quality=None,
    save_alpha=False,
):
    """exportRaster keywords, including the citation in the image description.

    image_description is written into the TIFF ImageDescription tag.
    title and description are the export metadata Metashape accepts.
    TIFFTAG_COPYRIGHT is not part of the Python API; the citation sidecar
    records that line next to the exports.

    tiff_big, tiff_tiled, and tiff_compression stay keyword arguments, as in
    the original script. export_raster moves them onto ImageCompression when
    the installed Metashape no longer accepts those keywords.
    """
    citation = embedded_citation()
    kwargs = {
        "path": path,
        "source_data": source_data,
        "image_description": citation,
        "title": export_title(product_label),
        "description": citation,
        "tiff_big": True,
        "tiff_tiled": True,
        "tiff_compression": tiff_compression_value(tiff_compression_name),
    }
    if save_alpha:
        kwargs["save_alpha"] = True
    if jpeg_quality is not None:
        kwargs["jpeg_quality"] = jpeg_quality
    return kwargs


def _with_image_compression(kwargs):
    image_compression_cls = getattr(Metashape, "ImageCompression", None)
    if image_compression_cls is None:
        raise TypeError("Metashape.ImageCompression is not available")
    pending = dict(kwargs)
    compression = image_compression_cls()
    if "tiff_big" in pending:
        compression.tiff_big = pending.pop("tiff_big")
    if "tiff_tiled" in pending:
        compression.tiff_tiled = pending.pop("tiff_tiled")
    if "tiff_compression" in pending:
        compression.tiff_compression = pending.pop("tiff_compression")
    if "jpeg_quality" in pending:
        compression.jpeg_quality = pending.pop("jpeg_quality")
    pending["image_compression"] = compression
    return pending


def export_raster(chunk, **kwargs):
    """Call exportRaster, adapting TIFF options to the installed Metashape API."""
    pending = dict(kwargs)
    folded = False
    while True:
        try:
            return chunk.exportRaster(**pending)
        except TypeError as exc:
            name = _unexpected_keyword(exc)
            if name is None:
                raise
            if name in TIFF_OPTION_KEYS and not folded:
                pending = _with_image_compression(pending)
                folded = True
                continue
            if name not in pending:
                raise
            pending.pop(name)


def report_user_settings():
    return [
        ("How to cite", CITATION_SENTENCE),
        ("Author", f"{AUTHOR}, {AFFILIATION}"),
        ("Software", f"{SOFTWARE_NAME} {VERSION} ({YEAR})"),
        (
            "Terms of use",
            "Citation or acknowledgment is required for publications, posters, and presentations.",
        ),
    ]


def export_report(chunk, path, proj_name):
    """Write the PDF report with the citation in the title and description.

    user_settings places the same lines on the Processing Parameters page.
    Releases that do not accept that argument still receive title and description,
    which the API has supported since they were added to exportReport.
    """
    citation = embedded_citation()
    title = export_title(f"{proj_name} report")
    try:
        chunk.exportReport(
            path,
            title=title,
            description=citation,
            user_settings=report_user_settings(),
        )
    except TypeError as exc:
        # Older bindings reject user_settings. Title and description are still set.
        # Other TypeErrors are processing failures and should surface.
        if "unexpected keyword" not in str(exc):
            raise
        chunk.exportReport(path, title=title, description=citation)


def citation_sidecar_text(proj_name, export_epsg):
    return (
        "How to cite\n"
        f"{CITATION_SENTENCE}\n"
        "\n"
        f"{AUTHOR}\n"
        f"{AFFILIATION}\n"
        f"{SOFTWARE_NAME} version {VERSION} ({YEAR})\n"
        f"{REPOSITORY_URL}\n"
        f"{COPYRIGHT_NOTICE}\n"
        "\n"
        "Use in a publication, poster, or presentation requires citation or acknowledgment.\n"
        "\n"
        "Products\n"
        f"- {proj_name}_report.pdf\n"
        f"- {proj_name}_dsm.tif\n"
        f"- {proj_name}_mosaic.tif\n"
        f"Export CRS: EPSG:{export_epsg}\n"
        "\n"
        "Metadata\n"
        "The citation is written into each GeoTIFF as the TIFF image description\n"
        "(exportRaster image_description) and as the export title and description.\n"
        "The PDF report uses the same text as its title and description, and lists\n"
        "it on the processing parameters page when that Metashape version allows it.\n"
        "The Metashape Python API does not expose TIFFTAG_COPYRIGHT, so that\n"
        "copyright tag is not embedded in the GeoTIFF. This file records it instead.\n"
        "This script does not write CSV files.\n"
    )


def citation_sidecar_path(export_dir, proj_name):
    return os.path.join(export_dir, f"{proj_name}_citation.txt")


def write_citation_sidecar(export_dir, proj_name, export_epsg):
    path = citation_sidecar_path(export_dir, proj_name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(citation_sidecar_text(proj_name, export_epsg))
    return path


def show_about(parent):
    from tkinter import messagebox

    messagebox.showinfo(f"About {SOFTWARE_NAME}", about_text(), parent=parent)


def ask_export_epsg(default_epsg, parent):
    from tkinter import messagebox, simpledialog

    while True:
        value = simpledialog.askstring(
            "Export CRS",
            "EPSG code for the exported DSM and orthomosaic.\n"
            f"The default is {DEFAULT_EXPORT_EPSG} (UTM zone 14N).\n"
            "Cameras and markers stay in WGS 84 (EPSG:4326).",
            initialvalue=str(default_epsg),
            parent=parent,
        )
        if value is None or not str(value).strip():
            return default_epsg
        code = parse_epsg_token(value)
        if code is not None:
            return code
        messagebox.showwarning(
            "Export CRS",
            "Enter a positive EPSG code such as 32614.",
            parent=parent,
        )


def select_paths(default_epsg, prompt_for_epsg):
    """UI for path selection. Returns None when the user cancels a folder prompt."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog

    root = tk.Tk()
    root.withdraw()

    show_about(root)

    # Step 1: Select Images
    messagebox.showinfo(
        "Step 1",
        "Select the folder containing your RAW RGB IMAGES\n\n" + GUI_CITE_LINE,
        parent=root,
    )
    img_dir = filedialog.askdirectory(parent=root)
    if not img_dir:
        return None

    # Step 2: Select Export Location
    messagebox.showinfo(
        "Step 2",
        "Select the folder where the PROJECT and EXPORTS will be saved",
        parent=root,
    )
    export_dir = filedialog.askdirectory(parent=root)
    if not export_dir:
        return None

    # Step 3: Input Project Name
    suggested_name = os.path.basename(export_dir)
    proj_name = simpledialog.askstring(
        "Project Name",
        "Enter the name for your project:",
        initialvalue=suggested_name,
        parent=root,
    )

    # Fallback to folder name if cancelled
    if not proj_name:
        proj_name = suggested_name

    if prompt_for_epsg:
        export_epsg = ask_export_epsg(default_epsg, root)
    else:
        export_epsg = default_epsg

    return img_dir, export_dir, proj_name, export_epsg


def run_metashape_automation(default_epsg, prompt_for_epsg):
    selected = select_paths(default_epsg, prompt_for_epsg)
    if not selected:
        return

    img_dir, export_dir, proj_name, export_epsg = selected
    print(f"Export CRS: EPSG:{export_epsg}")

    # Define paths
    project_path = os.path.join(export_dir, f"{proj_name}.psx")
    doc = Metashape.Document()
    chunk = doc.addChunk()

    # Define CRS. The project and markers stay in WGS 84. Only the export changes.
    crs_wgs84 = Metashape.CoordinateSystem(f"EPSG::{PROJECT_EPSG}")
    crs_export = Metashape.CoordinateSystem(f"EPSG::{export_epsg}")

    chunk.crs = crs_wgs84
    chunk.marker_crs = crs_wgs84

    # 1. Add Photos
    photos = [os.path.join(img_dir, f) for f in os.listdir(img_dir) if f.lower().endswith(('.jpg', '.jpeg', '.tif', '.tiff'))]
    if not photos:
        print("No valid photos found. Closing script.")
        return
    chunk.addPhotos(photos)

    # 2. Match and Align (High Accuracy)
    chunk.matchPhotos(downscale=1, generic_preselection=True, reference_preselection=True,
                      keypoint_limit=40000, tiepoint_limit=4000)
    chunk.alignCameras(adaptive_fitting=True)

    # 3. Detect Cross Non-Coded Targets
    print("Detecting cross non-coded targets...")
    chunk.detectMarkers(target_type=Metashape.CrossTarget, tolerance=15, maximum_residual=10)

    # Save and CLOSE to release lock for manual intervention
    doc.save(project_path)
    doc.clear()
    print(f"\n[CHECKPOINT] Detection complete. Project file lock released.")

    # --- MANUAL INTERVENTION ---
    print(f"\nACTION REQUIRED:")
    print(f"1. Open Metashape GUI and load: {project_path}")
    print("2. Adjust your markers as needed.")
    print("3. IMPORTANT: Save the project and CLOSE Metashape completely.")
    input("\nOnce Metashape is closed, press ENTER here to resume processing...")

    # 4. Re-open the document in the script
    doc = Metashape.Document()
    doc.open(project_path)
    chunk = doc.chunk

    # 5. Optimize Cameras
    print("Optimizing cameras...")
    chunk.optimizeCameras(fit_f=True, fit_cx=True, fit_cy=True, fit_k1=True, fit_k2=True, fit_k3=True,
                          fit_p1=True, fit_p2=True, fit_corrections=True)

    # 6. Build Products (Depth Maps + Point Cloud)
    print("Building products... this may take a while.")
    chunk.buildDepthMaps(downscale=2, filter_mode=Metashape.MildFiltering)
    chunk.buildPointCloud()

    proj = Metashape.OrthoProjection()
    proj.crs = crs_export

    # Build DEM and Orthomosaic
    chunk.buildDem(source_data=Metashape.PointCloudData, projection=proj)
    chunk.buildOrthomosaic(surface_data=Metashape.ElevationData, projection=proj, refine_seamlines=True)

    doc.save()

    # 7. Exports
    print("Exporting results...")
    report_path = os.path.join(export_dir, f"{proj_name}_report.pdf")
    export_report(chunk, report_path, proj_name)

    # Export DSM
    export_raster(chunk, **raster_export_kwargs(
        path=os.path.join(export_dir, f"{proj_name}_dsm.tif"),
        source_data=Metashape.ElevationData,
        product_label=f"{proj_name} DSM",
        tiff_compression_name="TiffCompressionLZW",
    ))

    # Export Mosaic with Alpha Channel and BigTIFF support
    export_raster(chunk, **raster_export_kwargs(
        path=os.path.join(export_dir, f"{proj_name}_mosaic.tif"),
        source_data=Metashape.OrthomosaicData,
        product_label=f"{proj_name} orthomosaic",
        tiff_compression_name="TiffCompressionJPEG",
        jpeg_quality=90,
        save_alpha=True,
    ))

    sidecar_path = write_citation_sidecar(export_dir, proj_name, export_epsg)

    print("\nAutomation complete! Files exported to your export folder.")
    print(f"Citation file: {sidecar_path}")


def main(argv=None):
    default_epsg, from_cli = parse_export_epsg(argv)
    print_how_to_cite()
    try:
        # A value passed with --export-epsg is used as-is. Otherwise the
        # Export CRS dialog opens with DEFAULT_EXPORT_EPSG filled in.
        run_metashape_automation(default_epsg, prompt_for_epsg=not from_cli)
    finally:
        print_how_to_cite()


if __name__ == "__main__":
    main()
