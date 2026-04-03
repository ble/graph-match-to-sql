MATCH (event:domain_sport_event)<-[airs]-(airing:domain_airing),
      (airing)-[airs_on]->(station:station),
      (event)-[:built_from]->(bronze_program:byod_program),
      (airing)-[:built_from]->(bronze_airing:byod_airing)
OPTIONAL MATCH (hometeam:domain_team)<-[homeedge:home_team_of]-(event)-[awayedge:away_team_of]->(awayteam:domain_team)
OPTIONAL MATCH (event)<-[:built_from]-(golden_prog:golden_program),
               (golden_prog)<-[:airs]-(golden_vid:golden_video_description)
OPTIONAL MATCH (hometeam_golden:golden_team)<-[:home_team_of]-(golden_prog)-[:away_team_of]->(awayteam_golden:golden_team)
