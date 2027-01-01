# Sound barriers

`research/datasets/barriers.json` is the one list of walls, berms and screens at the modeled sites. It also lists the barrier types shown on the Modeling page.

## Adding or changing a barrier

1. Find the newest sharp overhead photo of the site and note its date. Older photos often miss walls built after complaints.
2. Trace the line in the site's model axes, in meters. Keep a bent wall as one line, so sound cannot slip between pieces.
3. Record the height and where it came from: `reported`, `estimated from shadows`, `assumed` or `not published`.
4. Set `in_model` to true only when a photo or a plan shows where the barrier stands and it has a height to use. List everything else with `in_model` false and say why.
5. Rerun the site: `tools/site_model.py run <site>` for sites in `research/sites/`, or `tools/noise.py <site>` for the rest.
6. Rebuild the lists: `tools/site_components.py build`, `tools/site_imagery.py index`, `tools/model_complaints.py` and `tools/noise_pages.py`.

`tools/noise.py <site>` needs the site's 3D scene from the twins project. Point `NOISE_SCENES` at its `twins` folder.

## What photos can show

| Question | Best source |
|---|---|
| Where the wall runs | Overhead photo, 30 cm per pixel or sharper |
| When it was built | Dated overhead photos, before and after |
| Height | Permit, plan or street-level photo with something of known size. Shadows were within 1 m in two of four tries |
| Solid or perforated | Street-level photo or product sheet |
| Gaps, doors and the base | Street-level photo or site visit |
| Roof screens | Angled aerial photo or building plans |

A wall in a photo does not show how much it helps. Complaints never change a model.
