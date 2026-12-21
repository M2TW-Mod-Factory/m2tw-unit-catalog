package catalog

#Sha256: =~"^[0-9a-f]{64}$"

#BodyClusterMember: {
	sha: #Sha256
	mod: string & != ""
	key: string & != ""
	h:   int & >=0
}

#BodyClusterEntry: {
	cid:  =~"^BF-[0-9]{4,}$"
	size: int & >=1
	members: [...#BodyClusterMember]
}

[string]: #BodyClusterEntry
