package catalog

#CuratedEntry: {
	msha:           =~"^[0-9a-f]{60,64}$"
	key:            string & != ""
	era:            string & != ""
	culture_region: string & != ""
	armour_level:   string & != ""
	source_cat:     string & != ""
	curated:        true
	labels: [...(string & != "")]
	...
}

[...#CuratedEntry]
