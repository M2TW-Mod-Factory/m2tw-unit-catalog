package catalog

#StratmapSkin: {
	code: string & != ""
	csha: string & =~"^[0-9a-f]{64}$"
	cid:  string & =~"^[0-9a-f]{16}$"
	mod:  string & != ""
	fac:  string & != ""
	dsha: string & =~"^[0-9a-f]{64}$"
	dp:   string
	occ:  string
}

#StratmapEntry: {
	msha:       string & =~"^[0-9a-f]{64}$"
	m8:         string & =~"^[0-9a-f]{8}$"
	key:        string & != ""
	mp:         string & != ""
	strat_role: "assassin" | "diplomat" | "spy" | "merchant" | "priest" | "princess" | "general" | "captain" | "navy" | "other"
	skels: [...string]
	source_cat: "15_stratmap"
	skins: [...#StratmapSkin] & [_, ...]
}

#StratmapCatalog: [...#StratmapEntry]
