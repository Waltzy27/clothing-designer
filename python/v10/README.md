# v10 package (staging)

`clothing_designer/` here is `python/source/Clothes_Designer_v10.py` split into modules by `python/tools/split_v8.py`.
It is the desktop app plus the reference engine for the v10 web port. CI still uses `python/clothing_designer` (v8)
until the TypeScript engine has been ported and verified; the two then swap in one step.

Run the desktop app: `cd python/v10 && python -m clothing_designer`
