package catalog

#WeaponDualModeEntry: {
	alt_mode:     "foot" | "mounted"
	archetype_id: string & != ""
	poses: {
		idle?:  string & =~"^/images/weapons_8view/.+_8view\\.webp$"
		ready?: string & =~"^/images/weapons_8view/.+_8view\\.webp$"
		hit?:   string & =~"^/images/weapons_8view/.+_8view\\.webp$"
	}
}

#WeaponsDualModeIndex: {
	schema_version: int & >=1
	entries: [string]: #WeaponDualModeEntry
}
