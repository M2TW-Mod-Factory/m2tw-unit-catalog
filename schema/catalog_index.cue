package catalog

#Sha256: =~"^[0-9a-f]{64}$"

#CatalogEntry: {
	short_code:      =~"^M2-[0-9]{5,}$"
	combo_sha256:    #Sha256
	category:        string & != ""
	md_file:         string & != ""
	primary_mod:     string & != ""
	primary_key:     string & != ""
	primary_faction: string & != ""
	mesh_sha256:     #Sha256
	diffuse_sha256:  #Sha256 | ""
	att_sha256:      #Sha256 | ""
	normal_sha256:   #Sha256 | ""
	skeletons: [...string]
	...
}

[...#CatalogEntry]
