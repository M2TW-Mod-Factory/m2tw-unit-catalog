package catalog

#WeaponItemType:
	"sword_1h" |
	"axe_1h" |
	"mace_1h" |
	"dagger" |
	"spear" |
	"lance" |
	"polearm" |
	"two_hand" |
	"bow" |
	"crossbow" |
	"firearm" |
	"shield" |
	"banner" |
	"ammo_quiver" |
	"scabbard_holster" |
	"stirrup_tack" |
	"artillery" |
	"equipment"

#WeaponItemTypeEntry: {
	m8:                 string & =~"^[0-9a-f]{8}$"
	key:                string & != ""
	item_type:          #WeaponItemType
	classified_by:      "keyword" | "kit_group" | "unit_skeleton" | "fallback_equipment"
	usage_modes: [...("foot" | "mounted")] & [_, ...]
	has_mode_toggle:    bool
	companion_slots: [...string]
	source_mod:         string
	source_unit:        string
	legacy_kit_group:   string
}

#WeaponItemTypeCatalog: {
	schema_version:     int & >=1
	total_count:        int & >=1
	unclassified_count: 0
	counts_by_type: [string]: int & >=0
	entries: [...#WeaponItemTypeEntry]
}
