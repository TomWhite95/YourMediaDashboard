package main

import "strings"

// foldAccents turns accented Latin letters into plain ones, enough to choose a letter icon.
var accents = strings.NewReplacer(func() []string {
	var pairs []string
	for plain, group := range map[string]string{
		"A": "ÀÁÂÃÄÅĀĂĄàáâãäåāăą", "C": "ÇĆĈĊČçćĉċč", "D": "Ďď", "E": "ÈÉÊËĒĔĖĘĚèéêëēĕėęě", "G": "ĜĞĠĢĝğġģ", "H": "Ĥĥ",
		"I": "ÌÍÎÏĨĪĬĮİìíîïĩīĭį", "J": "Ĵĵ", "K": "Ķķ", "L": "ĹĻĽĺļľ", "N": "ÑŃŅŇñńņň", "O": "ÒÓÔÕÖŌŎŐòóôõöōŏő", "R": "ŔŖŘŕŗř",
		"S": "ŚŜŞŠȘśŝşšș", "T": "ŢŤȚţťț", "U": "ÙÚÛÜŨŪŬŮŰŲùúûüũūŭůűų", "W": "Ŵŵ", "Y": "ÝŶŸýŷÿ", "Z": "ŹŻŽźżž",
	} {
		for _, r := range group {
			pairs = append(pairs, string(r), plain)
		}
	}
	return pairs
}()...)

func foldAccents(s string) string { return accents.Replace(s) }
