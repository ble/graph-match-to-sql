MATCH (a:User)-[r]->(b:Account)
OPTIONAL MATCH (b)-[s]->(c:Profile)-[t]->(d:Avatar)