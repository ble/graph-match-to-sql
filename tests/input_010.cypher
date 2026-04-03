MATCH (a:Person)-[r]-(b:Company)
OPTIONAL MATCH (b)-[s]-(c:Address)