package catalog

#WeaponPreviewPrototypeItem: {
	id:                 string & != ""
	title:              string & != ""
	source_mod:         string & != ""
	source_unit:        string & != ""
	state:              "primary_active" | "secondary_active" | "mounted" | "accessory"
	mannequin_rig:      "SK-01" | "SK-01+SK-MNT"
	mannequin_tint_hex: =~"^#[0-9a-fA-F]{6}$"
	mannequin_opacity:  number & >0 & <=1
	empty_primary:      bool
	image:              string & =~"^/images/_weapon_proto/.+\\.webp$"
	triangles:          int & >0
}

#WeaponPreviewPrototypeList: [...#WeaponPreviewPrototypeItem]
