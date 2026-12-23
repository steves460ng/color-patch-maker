<p align="center">
  <img src="docs/assets/icon.png" width="112" alt="Color Patch Maker icon">
</p>

<h1 align="center">Color Patch Maker</h1>

<p align="center">
  <b>English</b> · <a href="README.ko.md">한국어</a>
</p>

<p align="center">
  CMYK patch charts that get you to the right color, printing only what you need
</p>

<p align="center">
  <a href="https://github.com/steves460ng/color-patch-maker/releases/latest"><b>Download for Windows</b></a> · Windows 10/11 x64 · ZIP, about 59 MB
</p>

<p align="center">
  <img src="docs/ui/screens/en/1600x900-selected.png" width="100%" alt="Color Patch Maker window: settings on the left, a 7×7 patch preview on the right">
</p>

When a printed color doesn't match the physical sample, nudging the numbers and reprinting over and over gets tedious. Enter the original CMYK value, and Color Patch Maker builds a print-ready PDF chart of nearby colors laid out by rules you choose. Put the print next to the sample, pick the closest patch, and use the CMYK value printed under it.

The interface follows your system language: Korean on Korean systems, English otherwise. You can choose Auto (system), 한국어 or English at the right end of the menu bar, next to the sheet information. Changes apply the next time you open the app.

## How it works

1. Enter the CMYK value of the color you want to match.
2. Choose a patch mode and step, and check the layout in the preview.
3. Create the PDF and print it.
4. Compare it with the physical sample and pick the closest patch.
5. Use that value, or click the patch in the preview to make it the new starting point and print again.

## Four patch modes

### Two-channel grid

Keeps the base color in the middle and changes two channels across and down in fixed steps. The other two channels stay the same. Use it when you want to adjust two channels together, such as "a little less magenta and a little more cyan".

- Channel pairs: CM, CY, CK, MY, MK, YK
- Step: any whole number from 1 percentage point
- Size: columns and rows set separately, 7×7 by default

<p align="center">
  <img src="docs/ui/screens/en/1600x900-grid.png" width="100%" alt="Two-channel grid preview">
</p>

### Start–end ramp

Divides the range between a start color and an end color evenly into the number of patches you choose. All four channels change together, so use it when three or more channels need adjusting, or to look closely at the range between two candidates you picked earlier.

Example: C40 M70 Y20 K0 → C30 M75 Y30 K5, 11 patches

| Patch | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| C | 40 | 39 | 38 | 37 | 36 | 35 | 34 | 33 | 32 | 31 | 30 |
| M | 70 | 71 | 71 | 72 | 72 | 73 | 73 | 74 | 74 | 75 | 75 |
| Y | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 | 30 |
| K | 0 | 1 | 1 | 2 | 2 | 3 | 3 | 4 | 4 | 5 | 5 |

<p align="center">
  <img src="docs/ui/screens/en/1600x900-ramp.png" width="100%" alt="Start–end ramp preview">
</p>

### Chroma and strength

Keeps the base color in the middle and spreads lower and higher ratios of it on both sides. One sheet compares "duller or more vivid" or "lighter or stronger" without working out an end color first. Chroma and strength have their own tabs.

- **Chroma:** keeps the gray component (the lowest of C, M and Y) and K, and scales only the remaining color component. Use it when the hue is right but the color looks too dull or too vivid.
- **Strength:** scales C, M, Y and K by the same ratio. Use it when the color is right but too strong or too light. Lightness changes too.
- Step: any whole number from 1% (10% by default). Per side: 3 steps by default (7 patches, 70% to 130%).
- Columns: `auto` puts all patches in one row with automatic patch size, or fits as many per row as possible when a patch size is set.

Example: C40 M70 Y20 K0, step 10%, 3 per side

| Ratio | 70% | 80% | 90% | 100% | 110% | 120% | 130% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Chroma | C34 M55 Y20 K0 | C36 M60 Y20 K0 | C38 M65 Y20 K0 | C40 M70 Y20 K0 | C42 M75 Y20 K0 | C44 M80 Y20 K0 | C46 M85 Y20 K0 |
| Strength | C28 M49 Y14 K0 | C32 M56 Y16 K0 | C36 M63 Y18 K0 | C40 M70 Y20 K0 | C44 M77 Y22 K0 | C48 M84 Y24 K0 | C52 M91 Y26 K0 |

The values are calculated on CMYK numbers, so the visible change may not be even. Values above 100 are held at 100 with a warning; the ratio between channels then breaks, and the hue may shift slightly.

<p align="center">
  <img src="docs/ui/screens/en/1600x900-chroma.png" width="100%" alt="Chroma preview">
</p>

<p align="center">
  <img src="docs/ui/screens/en/1600x900-strength.png" width="100%" alt="Strength preview">
</p>

## Output built for the print shop

- **Whole-number CMYK only.** The printer outputs whole numbers, so every patch value and label is a whole number. Decimals are rejected with a message, never rounded.
- **One file, one page.** Works with RIPs that can't separate pages. When the patches don't fit on one sheet, they are split into several single-page PDFs named `_01`, `_02`, and so on.
- **Every patch is labeled with its CMYK value,** ready to read off the print. The base color and the ramp's start and end are marked. To fit more patches on small media, turn off **Show patch labels** under Layout: patches can then shrink to 5 mm (on a card, 10 mm patches fit 28 per card instead of 8). The print then carries no values, so look them up with **File → Open work…**.
- **Colors are saved as vectors and checked again.** Every patch is written as a DeviceCMYK vector, and the PDF is read back to confirm the values and positions.
- **Existing files are never overwritten.** File names carry the input values (for example `C40_M70_Y20_K0_CM_s1.pdf`), and `_v2` is added if the name is taken. To use your own name, type it in the file name box above **Create PDFs**; leave it blank for the automatic name. Names Windows can't use (such as `a:b` or `CON`) are flagged instead of changed.
- **Values beyond 0–100% are held at 0 and 100.** If the edge of a grid or the high side of chroma or strength goes out of range, you get a warning, and patches that end up with the same value are still printed.

## The window

| Area | What it does |
| --- | --- |
| Menu bar | **File → Open work…** reopens an earlier output. The sheet size and the language selector sit at the right end. |
| Mode tabs | Switch between Grid (two-channel grid), Ramp (start–end ramp), Chroma and Strength. Each tab keeps its own inputs. |
| Settings | Enter CMYK, step and patch counts. Invalid values are flagged right under the field. |
| Layout | Set the sheet (305×505 mm by default), margin (20 mm by default), patch size (auto or mm), patch spacing and whether patch labels are printed. |
| Preview | Shows the patch layout at the sheet's true proportions, with page buttons when the output spans several sheets. |
| Selected patch | Shows the values of the patch you clicked and puts them into the next run as the base, start or end. |
| Notices and save | Show warnings and results. Choose the save folder, optionally type a file name, and create the PDF. |

The window stays responsive while the PDF is being made. When it finishes, you see the list of files and the check result, and **Open folder** takes you straight there. The save folder and layout settings come back the next time you open the app.

Expand Layout to choose **Default** (305×505 mm) or **Card** (85.6×54 mm). Save the sheet, margin, spacing and patch size you use often under a name with **Save template**. Saving over an existing name asks first, and only templates you created can be deleted. **Reset to defaults** resets only the layout and keeps your colors, patch counts and save folder.

The Card template uses a 2 mm margin and 18 mm patches, fitting up to 8 patches (4×2) per card. A 7×7 grid becomes 8 PDFs and a 3×3 grid becomes 2, with labels for every CMYK value.

### Opening earlier work

Choose **File → Open work…** (Ctrl+O) and pick the `.json` file saved next to a PDF. After you confirm, the mode, its inputs and the layout come back as they were when that PDF was made, and the preview jumps to that sheet. Click a patch to read its values, which is how you find the value of a patch printed without labels. If the PDF is in the same folder, it is checked again. Opening only reads the files; it never changes them.

## What's new

**0.2.1 (December 2026)**
- **Scrolling no longer changes your settings.** Turning the mouse wheel over the channel, template or language selector, or over the mode tabs, used to change the selection. Now only a click or the keyboard does.
- The file name preview keeps updating even before you choose a save folder.
- In Ramp, Chroma and Strength, a patch size too large for the sheet now gives an error about the patch size, not the columns.

**0.2.0 (December 2026)**
- **New Chroma and Strength tabs.** Keep the base color in the middle and compare duller or more vivid (chroma), or lighter or stronger (strength), versions on one sheet.
- The tabs now have short names: **Grid, Ramp, Chroma, Strength**.

**0.1.0 (December 2026)**
- **Choose the file name** when saving. Leave it blank to keep the automatic name.
- **Turn off patch labels** to fit more, smaller patches (down to 5 mm) on small media such as cards.
- **File → Open work…** reopens an earlier PDF's settings from its `.json` file, so you can read the values of unlabeled patches or carry on from that run.
- A menu bar at the top now holds the File menu, the sheet size and the language selector.
- Downloads now come from the GitHub Releases page, and the ZIP name includes the version number.
- The command-line program `cpm.exe` has been removed. Everything is done in the app.

## Download and install

For Windows 10/11 x64. There is no installer; just unzip and run.

1. Open the [latest release](https://github.com/steves460ng/color-patch-maker/releases/latest) and download `ColorPatchMaker-<version>-windows-x64.zip` under **Assets** (about 59 MB). Earlier versions are on the [Releases](https://github.com/steves460ng/color-patch-maker/releases) page.
2. Unzip it wherever you like.
3. Run `ColorPatchMaker.exe` from the unzipped folder.

- Don't move the program file on its own. It needs the `_internal` folder next to it, so move the whole folder. To start it from the desktop, use a shortcut instead of a copy.
- The program isn't signed, so Windows may show "Windows protected your PC" the first time. Choose **More info → Run anyway**. If your work PC blocks it, ask your administrator.
- You don't need to install Python.

## Good to know

- Colors on screen are for reference only. Always judge color from the print.
- The CMYK values stored in the PDF are checked, but a RIP or printer may still change the color, and that can't be guaranteed.
- Prints have no header, only one line of CMYK values under each patch. The base color is marked `*` and the ramp's start and end `>` and `<`. Patch IDs appear in the app when you select a patch.
- Labels shrink from 7 pt to as small as 4.5 pt to fit the patch. At 4.5 pt a loupe helps. If even that size doesn't fit, the app asks you to make the patches larger or use fewer of them. Turning labels off removes this limit.
