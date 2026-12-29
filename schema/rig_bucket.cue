package catalog

#RigBucketSummary: {
	id:      "humanoid" | "mount" | "fantasy_nonhuman" | "siege" | "weapons"
	meshes:  int & >=0
	skins:   int & >=0
	curated: int & >=0
	size_kb: int & >=1
}

[...#RigBucketSummary]
