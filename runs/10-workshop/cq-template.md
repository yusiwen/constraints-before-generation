# Competency question template (chapter 10)

Fill the third column before anything else. A question whose `needs` column names nothing you
have is not a question to answer — it is a source to find.

| id | question | needs |
|---|---|---|
| CQ01 | Which LEI belongs to this legal name? | legalName |
| CQ02 | Which entities does this alias resolve to? | otherNames, @alias->entity |
| CQ03 | Is this LEI well formed and still issued? | lei, registrationStatus |
| CQ04 | Which jurisdiction is this entity registered in? | jurisdiction |
| CQ05 | When does this registration come up for renewal? | nextRenewalDate, lastUpdateDate |
| CQ06 | Which entities match a sanctions listing by name? | otherNames, @alias->listing |
| CQ07 | Which entities have an address in country X? | legalAddress |
| CQ08 | Which entities changed status since date D? | lastUpdateDate, registrationStatus |
| CQ09 | Which aliases are written in a non-Latin script? | otherNames, legalNameLang |
| CQ10 | Which entities are flagged non-conforming? | conformityFlag |
| CQ11 | Which entities are ACTIVE with a LAPSED registration? | entityStatus, registrationStatus |
| CQ12 | Which entities have no alias at all? | otherNames |
| CQ13 | Who is the legal parent of this entity? | parentLei, @entity->entity |
| CQ14 | What is the ownership chain up to the ultimate parent? | parentLei, @entity->entity |
| CQ15 | Which entities were registered before 2015? | creationDate |
| CQ16 | What was this entity's address at a given date? | @address_history |
| CQ17 | Which legal forms dominate in each jurisdiction? | legalForm, jurisdiction |
| CQ18 | Which entities appear on both a sanctions list and a registry? | lei, @alias->listing |
