'use strict';

// Geometry only. Relationships and group memberships come from the domain.
function layoutTopologyGroups(groups, availableWidth) {
  const width = Math.max(320, availableWidth), margin = 20, gap = 20;
  const columns = Math.max(1, Math.min(3, Math.floor((width - margin * 2 + gap) / 380)));
  const groupWidth = (width - margin * 2 - gap * (columns - 1)) / columns;
  const placements = [];
  let y = margin;
  for (let start = 0; start < groups.length; start += columns) {
    const row = groups.slice(start, start + columns).map((group, column) => {
      const cardColumns = Math.max(1, Math.floor((groupWidth - 32 + 10) / 164));
      const cardWidth = (groupWidth - 32 - (cardColumns - 1) * 10) / cardColumns;
      const headerHeight = group.context_ids.length ? 120 : 94;
      const rows = Math.ceil(group.visible_ids.length / cardColumns);
      const height = group.open ? headerHeight + rows * 64 + 48 : 112;
      const x = margin + column * (groupWidth + gap);
      return {group, x, y, width: groupWidth, height, headerHeight,
        cards: group.open ? group.visible_ids.map((id, index) => ({id,
          x: x + 16 + (index % cardColumns) * (cardWidth + 10),
          y: y + headerHeight + Math.floor(index / cardColumns) * 64,
          width: cardWidth, height: 54})) : []};
    });
    placements.push(...row);
    y += Math.max(...row.map(item => item.height)) + gap;
  }
  return {groups: placements, width, height: Math.max(240, y)};
}

function layoutTopologyMesh(nodes, availableWidth) {
  const width = Math.max(320, availableWidth), margin = 28, top = 76, gap = 30;
  const columns = Math.max(1, Math.min(5, Math.floor((width - margin * 2 + gap) / 220)));
  const cardWidth = Math.min(190, (width - margin * 2 - gap * (columns - 1)) / columns);
  const usedWidth = columns * cardWidth + (columns - 1) * gap;
  return {width, height: Math.max(260, Math.ceil(nodes.length / columns) * 112 + top + margin),
    cards: nodes.map((node, index) => ({id: node.id,
      x: (width - usedWidth) / 2 + (index % columns) * (cardWidth + gap),
      y: top + Math.floor(index / columns) * 112, width: cardWidth, height: 54}))};
}

if (typeof module !== 'undefined') module.exports = {layoutTopologyGroups, layoutTopologyMesh};

function layoutTopologyTree(items, availableWidth, options) {
  const opts = options || {};
  const maxColumns = opts.maxColumns || 6;
  const width = Math.max(360, availableWidth), margin = 30, gap = 22;
  const columns = Math.max(1, Math.min(maxColumns, Math.floor((width - margin * 2 + gap) / 220)));
  const cardWidth = Math.min(212, (width - margin * 2 - gap * (columns - 1)) / columns);
  const levels = new Map();
  for (const item of items) {
    if (!levels.has(item.depth)) levels.set(item.depth, []);
    levels.get(item.depth).push(item);
  }
  const cards = [];
  const cardById = new Map();
  let y = 36;
  for (const depth of [...levels.keys()].sort((a, b) => a - b)) {
    const nodes = levels.get(depth);
    const parentIds = [...new Set(nodes.map(n => n.parentId).filter(Boolean))];
    const singleParent = parentIds.length === 1 ? cardById.get(parentIds[0]) : null;
    for (let start = 0; start < nodes.length; start += columns) {
      const row = nodes.slice(start, start + columns);
      const rowColumns = row.length;
      const rowWidth = rowColumns * cardWidth + (rowColumns - 1) * gap;
      let startX = (width - rowWidth) / 2;
      if (singleParent) {
        const parentCenter = singleParent.x + singleParent.width / 2;
        startX = Math.max(margin, Math.min(width - margin - rowWidth, parentCenter - rowWidth / 2));
      }
      row.forEach((item, index) => {
        const placed = Object.assign({}, item, {
          x: startX + index * (cardWidth + gap),
          y,
          width: cardWidth,
          height: item.switch || item.group ? 76 : 68
        });
        cards.push(placed);
        cardById.set(placed.id, placed);
      });
      y += 118;
    }
    y += 28;
  }
  return {width, height: Math.max(320, y + 32), cards};
}

function layoutTopologyRadial(items, availableWidth, availableHeight) {
  const width = Math.max(760, availableWidth || 960);
  const height = Math.max(560, availableHeight || 640);
  const cardWidth = 196, cardHeight = 66;
  const roots = items.filter(item => item.depth === 0);
  const tier1 = items.filter(item => item.depth === 1);
  const tier2 = items.filter(item => item.depth === 2);
  const tier3 = items.filter(item => item.depth >= 3);
  const ring1 = tier1.concat(tier2);
  const r1Count = Math.max(1, ring1.length);
  const radius1 = Math.max(210, Math.min(width, height) * 0.32, (r1Count * 115) / (2 * Math.PI));
  const radius2 = radius1 + Math.max(210, Math.ceil(tier3.length / 8) * 95);
  const totalSpan = (tier3.length ? radius2 : radius1) * 2 + 280;
  const canvasW = Math.max(width, totalSpan);
  const canvasH = Math.max(height, totalSpan * 0.82);
  const cx = canvasW / 2, cy = canvasH / 2;
  const cards = [];
  const angleById = new Map();

  roots.forEach((item, idx) => {
    const offset = (idx - (roots.length - 1) / 2) * (cardWidth + 24);
    cards.push(Object.assign({}, item, {
      x: cx + offset - cardWidth / 2,
      y: cy - cardHeight / 2,
      width: cardWidth,
      height: cardHeight
    }));
  });

  ring1.forEach((item, idx) => {
    const angle = -Math.PI / 2 + (2 * Math.PI * idx) / r1Count;
    angleById.set(item.id, angle);
    cards.push(Object.assign({}, item, {
      x: cx + Math.cos(angle) * radius1 - cardWidth / 2,
      y: cy + Math.sin(angle) * radius1 - cardHeight / 2,
      width: cardWidth,
      height: item.group || item.switch ? 74 : cardHeight
    }));
  });

  if (tier3.length) {
    const parentId = tier3[0].parentId;
    const baseAngle = parentId && angleById.has(parentId) ? angleById.get(parentId) : -Math.PI / 2;
    const perRing = 12;
    tier3.forEach((item, idx) => {
      const subRing = Math.floor(idx / perRing);
      const indexInRing = idx % perRing;
      const countInRing = Math.min(perRing, tier3.length - subRing * perRing);
      const spread = Math.min(Math.PI * 1.65, Math.max(Math.PI * 0.55, countInRing * 0.28));
      const angle = countInRing === 1
        ? baseAngle
        : baseAngle - spread / 2 + (spread * indexInRing) / (countInRing - 1);
      const r = radius1 + 195 + subRing * 115;
      cards.push(Object.assign({}, item, {
        x: cx + Math.cos(angle) * r - cardWidth / 2,
        y: cy + Math.sin(angle) * r - cardHeight / 2,
        width: cardWidth,
        height: cardHeight
      }));
    });
  }

  return {width: canvasW, height: canvasH, cards};
}

if (typeof module !== 'undefined') {
  module.exports.layoutTopologyTree = layoutTopologyTree;
  module.exports.layoutTopologyRadial = layoutTopologyRadial;
}
