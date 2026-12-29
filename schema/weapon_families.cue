package catalog

#WeaponVariantRef: {
	m8:          string & =~"^[0-9a-f]{8}$"
	key:         string & != ""
	variant:     string & != ""
	code:        string
	legacy_sub:  string
}

#WeaponFamily: {
	family_id:       string & != ""
	display_name:    string & != ""
	item_type:       string & != ""
	source_mod:      string
	source_unit:     string
	group_name:      string
	usage_modes: [...("foot" | "mounted")] & [_, ...]
	has_mode_toggle: bool
	companion_slots: [...string]
	variant_count:   int & >=1
	variants: [...#WeaponVariantRef] & [_, ...]
}

#WeaponFamilyCatalog: {
	schema_version: int & >=1
	family_count:   int & >=1
	variant_total:  int & >=1
	families: [...#WeaponFamily]
}
