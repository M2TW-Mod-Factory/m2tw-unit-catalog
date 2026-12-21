package catalog

#MoveRule: {
	keys: [...(string & != "")]
	labels: [...(string & != "")]
}

#CurationRules: {
	version:     int & >=1
	description: string
	moves: {
		[string]: #MoveRule | [...#MoveRule]
	}
	default_labels: {
		[string]: [...(string & != "")]
	}
}

#CurationRules
