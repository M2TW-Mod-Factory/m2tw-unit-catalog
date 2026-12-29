package catalog

#Weapon8ViewEntry: {
	m8:                 string & =~"^[0-9a-f]{8}$"
	key:                string & != ""
	kit_group:          string & != ""
	source_mod:         string & != ""
	source_unit:        string & != ""
	archetype_id:       "foot_1h" | "foot_1h_shield" | "foot_2h" | "foot_ranged" | "mounted_lance" | "mounted_ranged" | "mounted_1h" | "mounted_1h_shield"
	mounted:            bool
	mannequin_rig:      "SK-01" | "SK-01+SK-MNT"
	empty_primary:      bool
	poses: {
		idle?:  string & =~"^/images/weapons_8view/.+_idle_8view\\.webp$"
		ready?: string & =~"^/images/weapons_8view/.+_ready_8view\\.webp$"
		hit?:   string & =~"^/images/weapons_8view/.+_hit_8view\\.webp$"
	}
	matched_groups: [...string]
	weapon_triangles: int & >=0
}

#Weapons8ViewIndex: {
	schema_version:         int & >=1
	turntable_angles_deg: [...int] & [0, 45, 90, 135, 180, 225, 270, 315]
	standard_poses: [...("idle" | "ready" | "hit")] & [_, ...]
	mannequin_tint_hex:     "#9aa0a6"
	mannequin_opacity:      0.45
	mounted_mannequin_mesh: string & != ""
	mounted_rider_offset: [0.0, 0.38, 0.70]
	rendered_count: int & >=0
	skipped_count:  int & >=0
	error_count:    int & >=0
	entries: [...#Weapon8ViewEntry]
}
