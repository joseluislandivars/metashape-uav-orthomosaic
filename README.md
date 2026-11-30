# metashape-uav-orthomosaic

Python script that uses the Agisoft Metashape Professional API to turn UAV RGB images into an orthomosaic, a digital surface model (DSM), and a PDF processing report. It aligns the photos, detects cross targets, pauses so you can check ground-control markers in the Metashape GUI, then optimizes the cameras and exports the products.

**Author:** Jose Luis Landivar Scott, Texas A&M AgriLife Research.

Tested on macOS. Windows and Linux work with the usual environment adjustments.

## How to cite

Orthomosaics were processed with metashape-uav-orthomosaic (Landivar Scott, 2026).

Jose Luis Landivar Scott (2026). *metashape-uav-orthomosaic* (version 1.0.0). Texas A&M AgriLife Research. https://github.com/joseluislandivars/metashape-uav-orthomosaic

The script prints that sentence when it starts and when it finishes, and shows it in the opening dialog. GitHub shows **Cite this repository** from [`CITATION.cff`](CITATION.cff). A paper or Zenodo DOI can be added there later. The file leaves a commented placeholder for it.

## Terms of use

This project is released under the [MIT License](LICENSE). Copyright (c) 2026 Jose Luis Landivar Scott.

Use in a publication, poster, or presentation requires citation or acknowledgment of the author. If your work includes a substantial contribution built on this software, discuss co-authorship with Jose Luis Landivar Scott before you submit.

## Requirements

1. **Agisoft Metashape Professional.** The standard edition does not include the Python API. An active Professional license is required.
2. **Anaconda or Miniconda**, to isolate the Python environment.
3. **The Metashape Python wheel** from the [Agisoft downloads page](https://www.agisoft.com/downloads/installer/).
   * macOS example: `metashape-2.3.1-cp39.cp310.cp311.cp312.cp313-abi3-macosx_11_0_universal2.macosx_10_13_x86_64.whl`
   * Windows and Linux: use the wheel for that operating system.
4. **tkinter**, for the folder prompts. It ships with Python on Windows and macOS. On some Linux systems install it with `sudo apt-get install python3-tk`.

## Install

```bash
git clone https://github.com/joseluislandivars/metashape-uav-orthomosaic.git
cd metashape-uav-orthomosaic
```

Create an environment and install the wheel you downloaded:

```bash
conda create -n metashape_env python=3.10 -y
conda activate metashape_env
```

```bash
# macOS example. Point pip at the wheel on your machine.
pip install /path/to/your/downloads/metashape-2.3.1-cp39.cp310.cp311.cp312.cp313-abi3-macosx_11_0_universal2.macosx_10_13_x86_64.whl

# Windows example:
# pip install C:\Users\Username\Downloads\metashape-2.3.1-cp37.cp38.cp39.cp310.cp311-none-win_amd64.whl
```

## Usage

```bash
conda activate metashape_env
python metashape_rgb.py
```

The script opens an About dialog with the citation, then asks for:

1. The folder of raw RGB images (`.jpg`, `.jpeg`, `.tif`, `.tiff`).
2. The folder for the Metashape project and the exports.
3. A project name. If you cancel that prompt, the export-folder name is used.
4. The export EPSG code. It is filled in as `32614`. Cancel or leave it blank to keep that default.

To set the export CRS without the dialog:

```bash
python metashape_rgb.py --export-epsg 32615
```

### Manual checkpoint

After alignment and cross-target detection the script saves the `.psx` project, releases the file lock, and waits.

1. Open the Metashape application and load the `.psx` file from the export folder.
2. Check and adjust the marker pins.
3. Save the project and close Metashape completely.
4. Return to the terminal and press Enter.

The script reloads the project, optimizes the cameras, and builds the depth maps, point cloud, DSM, orthomosaic, and report.

## Coordinate reference systems

Cameras and markers stay in WGS 84 (EPSG:4326). The DSM and orthomosaic are exported in UTM zone 14N (EPSG:32614) unless you change that code.

Change the export CRS in any of these ways:

* Accept or edit the code in the Export CRS dialog.
* Pass `--export-epsg`. For example, `--export-epsg 32615` is UTM zone 15N.
* Edit `DEFAULT_EXPORT_EPSG` at the top of `metashape_rgb.py`.

## Exports

For a project named `field1`, the export folder receives:

* `field1.psx` — Metashape project
* `field1_report.pdf` — processing report. The title, description, and processing-parameter notes include the citation.
* `field1_dsm.tif` — digital surface model (BigTIFF, tiled, LZW)
* `field1_mosaic.tif` — orthomosaic (BigTIFF, tiled, JPEG quality 90, alpha channel)
* `field1_citation.txt` — citation sidecar

Each GeoTIFF receives the citation in the TIFF image description (`image_description`) and in the export title and description. The Metashape Python API has no `TIFFTAG_COPYRIGHT` field, so that tag is left unset and the copyright line is stored in the sidecar. The image description carries the same citation and copyright sentence. The script does not write CSV files.

## Processing notes

* Photo matching uses high accuracy (`downscale=1`), generic and reference preselection, a keypoint limit of 40000, and a tiepoint limit of 4000.
* Markers are non-coded cross targets (`Metashape.CrossTarget`), tolerance 15, maximum residual 10.
* Depth maps use `downscale=2` and mild filtering. The DEM is built from the point cloud. The orthomosaic is built on the DEM with seamlines refined.

## License

MIT. Copyright (c) 2026 Jose Luis Landivar Scott. See [LICENSE](LICENSE).
