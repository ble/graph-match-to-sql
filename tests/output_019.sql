FROM entities a
JOIN links r ON (
  a.label='Person' AND
(a.entity_id = r.src_entity_id or a.entity_id = r.dst_entity_id) AND
r.label='KNOWS')
JOIN entities b ON (
  b.label='Person' AND
(b.entity_id = r.src_entity_id or b.entity_id = r.dst_entity_id))
