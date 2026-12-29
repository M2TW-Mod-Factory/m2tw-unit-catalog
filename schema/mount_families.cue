package catalog

#MountVariantRef: {
	msha:       string & =~"^[0-9a-f]{64}$"
	key:        string & != ""
	source_mod: string
	skels: [...string]
	skin_count: int & >=0
}

#MountFamily: {
	family_id:      string & != ""
	base_mesh_name: string & != ""
	unified_rig:    string & != ""
	anim_sets: [...string]
	variant_count: int & >=1
	total_skins:   int & >=0
	variants: [...#MountVariantRef] & [_, ...]
}

#MountFamilyCatalog: {
	schema_version: int & >=1
	family_count:   int & >=1
	mesh_total:     int & >=1
	collapsed_diff: int & >=0
	families: [...#MountFamily]
}
