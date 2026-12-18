# Manual: Drawing and the Vector Tools

Sketching on the board, and the optional vector tools. Back to [[User-Manual]].

## Draw Mode

**Draw Mode** (D, or Edit > Tools) paints strokes on the board with the chosen color and width. The **Eraser** (E) removes whole strokes it passes over; one drag is one undo step. **Pencil Fidelity...** sets how closely the pencil follows the pointer.

## Simple shapes

**Rectangle Tool** (Shift+R), **Circle Tool** (Shift+O) and **Line Tool** (Shift+I) draw shapes on the board. **Connect References** (Shift+C) draws a connection between two items ([[Manual-Organize-and-Find]]).

## The vector tools (optional)

The vector tools are off by default, since FormRef is a reference board first. Turn them on in **Preferences > Vector tools > Vector drawing tools**; they appear at once, and turning them off hides them again. Paths already on a board draw, move and export either way.

With them on:

| Tool or menu | Key | What it does |
| --- | --- | --- |
| Pen Tool | Shift+P | Draws Bézier paths point by point |
| Curvature Tool | Shift+~ | Draws smooth curves through points |
| Pencil Tool | Shift+N | Draws a freehand path |
| Direct Selection Tool | A | Moves single anchor points and handles |
| Insert > Shapes | | Add Polygon..., Add Star..., Add Arc, Add Spiral, Add Rectangular Grid, Add Polar Grid |
| Organize > Path | | Convert to Path, Join (Ctrl+Shift+E), Cut Path at Selected Anchor (Ctrl+Shift+X), Average..., Add Anchor Points, Delete Segment, Simplify Path, Smooth Path, Reverse Path Direction, Offset Path..., Outline Stroke, Round Corners..., Square Corners |
| Organize > Pathfinder | | Unite, Minus Front, Intersect, Exclude, Minus Back, Divide, Trim, Merge and Crop shapes |
| View > Smart Guides | Ctrl+U | Snaps to the edges and centers of other items while dragging |

The inspector sets stroke, arrowheads and gradient fills for paths.

## Related

[[Canvas]] · [[Manual-Canvas-and-Cards]]
