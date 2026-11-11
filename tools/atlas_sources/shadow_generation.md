# SHADOW source processing

Tool: built-in imagegen, transparent_background=true. No CLI/API key used.
Input references: the four user-supplied SHADOW portrait/movement/combat/alternate-combat images.

Prompts requested: preserve the hooded mechanical skeleton, black cape, brass armor and
dual daggers; preserve the 4-column, 3-row action/combat pose ordering; remove the white
background and outer frame; preserve complete golden blade effects; use genuine transparent
alpha with natural antialiased edges and no matte halo. The two wall poses were mirrored to
reach toward the right wall. The portrait was the identity reference for a 4-column, 2-row
idle/walking sheet (idle, six walking poses, spare idle). The final three attack frames from
the alternate sheet are mapped separately as air_combat.0 through air_combat.2.

The initial walking output was rejected for gray haze. Final cleanup prompt:

> Remove ALL the gray smoky haze and background speckles around these eight sprites.
> Keep ONLY the eight solid hooded mechanical characters, daggers and capes, each isolated
> on a completely empty fully transparent alpha canvas. Clean precise antialiased cutout
> edges, zero white or gray halo, zero floor shadow, zero smoke. Preserve exact 4 columns
> 2 rows, same eight poses and body proportions. The background must be truly empty
> transparent, including between legs and cape gaps.

Import separates movement silhouettes from adjacent-row fragments; combat crops retain
detached particles. The uniform builder normalizes all 34 runtime frames to the existing
512-pixel cells and body anchor. Source sheets are build inputs only, never extra runtime textures.
