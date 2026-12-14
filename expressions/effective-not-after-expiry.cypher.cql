MATCH (r:Registration)
WHERE r.lastUpdateDate > r.nextRenewalDate
RETURN r.lei AS lei, r.lastUpdateDate AS lastUpdate, r.nextRenewalDate AS nextRenewal
