# Website layout

Open [the overview](../index.html) from an extracted copy of the repository. The ten pages use relative links, local fonts and precomputed outputs. No web server or build step is required for viewing.

## Navigation

[layout.py](layout.py) defines the page paths, study order and labels. It updates marked sections of the HTML pages and the two case templates. To change navigation, edit the script and run these commands from the repository root.

```sh
python site/layout.py
python site/layout.py --check
python -m unittest test_site
```

For case content, edit [the inventory template](../dashboard.html.in) or [the foundry template](../foundry/brief.template.html) and [regenerate the model outputs](../README.md#reproduce). The overview, study indexes and study content live in their own HTML files.

## Reproducible views

[interactions.js](interactions.js) reads scenario inputs from the URL. For example, [the 6% cover plan](../foundry/studies/allocation/index.html?plan=step) carries its approved release to [the risk study](../foundry/studies/risk/index.html?plan=step). Only the five policies evaluated under the original capacity limits transfer directly. In the risk study, the cover sweep is a separate comparison.

**All pages** opens the directory. Press Ctrl+K or ⌘+K to toggle it and Escape to close. **Copy view** uses the public Pages address when opened from local files. The link contains scenario choices and never includes a local file path.

## Assets

The two case illustrations are local SVG files. The bundled Latin WOFF2 files for [IBM Plex](https://github.com/IBM/plex) Sans and Mono come from [Fontsource](https://fontsource.org/fonts/ibm-plex-sans) and are distributed under the [SIL Open Font License 1.1](fonts/OFL.txt).
