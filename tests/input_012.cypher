MATCH (x:Customer)-[rel]->(y:Order)
OPTIONAL MATCH (y)<-[link]-(z:Payment)