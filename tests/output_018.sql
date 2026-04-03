FROM entities a
JOIN links r ON (
  a.label='Employee' AND
(a.entity_id = r.src_entity_id or a.entity_id = r.dst_entity_id))
JOIN entities b ON (
  b.label='Department' AND
(b.entity_id = r.src_entity_id or b.entity_id = r.dst_entity_id))
JOIN links s ON (
  s.src_entity_id = b.entity_id or s.dst_entity_id = b.entity_id)
JOIN entities c ON (
  c.label='Company' AND
(c.entity_id = s.src_entity_id or c.entity_id = s.dst_entity_id))
WHERE c.country = 'USA'
