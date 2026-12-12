# Library provenance

Official KiCad libraries downloaded from the **9.0.0** tag:

- https://gitlab.com/kicad/libraries/kicad-symbols/-/tree/9.0.0
- https://gitlab.com/kicad/libraries/kicad-footprints/-/tree/9.0.0

`DoorAlarm.kicad_sym` in the project root is a compact, renamed subset of these official symbols. Inherited transistor symbol geometry was flattened so the subset is self-contained. Electrical pins and drawing geometry are retained. Values, datasheet properties and footprints are set on the placed schematic instances. The CD4093 uses the pin-compatible HEF4093B gate drawing with the value and package changed to CD4093BE/DIP-14.

The corresponding official footprints are provided under `footprints/`. Project-level library tables point to these files. Global KiCad libraries are not required for this supplied subset. See the downloaded license files for the KiCad library license and design-output exception.

The legacy GitHub `4xxx.lib` was used only during initial discovery and is not a dependency. The IEEE library was inspected during selection; the final NAND drawing uses `4xxx:HEF4093B`.

Manufacturer datasheets are not redistributed in this repository (they belong to their manufacturers). Download them from the links in `Circuit_Explanation.md`: TI NE555, CD4093B, CD4013B and 2N3904.

Revision 1.4 adds Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical copied unchanged from the official KiCad 9.0.7 macOS bundle. Its library table entry is project-local; the existing KiCad footprint license applies. The Bourns package/pin drawing is https://www.bourns.com/docs/product-datasheets/3296.pdf.
