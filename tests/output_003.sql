FROM entities x
JOIN links link ON (
  (link.src_entity_id = x.entity_id or link.dst_entity_id = x.entity_id) AND
x.label='Company')
JOIN entities y ON (
  (y.entity_id = link.src_entity_id or y.entity_id = link.dst_entity_id) AND
y.label='Product')
