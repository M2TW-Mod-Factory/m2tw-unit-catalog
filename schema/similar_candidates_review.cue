// CUE contract for side-by-side similar-body manual review candidates.
package catalog

#ReviewMeshRef: {
	id:            string & != ""
	key:           string & != ""
	sha:           =~"^[0-9a-f]{64}$"
	body_max_tris: int & >=0
	img:           string
	mod:           string
	mp:            string
}

#ReviewCandidatePair: {
	score:         number & >=0 & <=1
	jaccard:       number & >=0 & <=1
	body_diff_pct: number | null
	dir:           string
	shared_groups: [...(string & != "")]
	a:             #ReviewMeshRef
	b:             #ReviewMeshRef
}

#SimilarCandidatesReview: {
	total_representatives:  int & >=0
	signatures_parsed:      int & >=0
	total_candidates_found: int & >=0
	top_candidates: [...#ReviewCandidatePair]
}
