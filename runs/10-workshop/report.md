# 第 10 章 · 建模工作坊：从十八个问题反推模型

- 问题 18 条，其中 **15** 条有字段可答、**3** 条无米下锅
- 记录字段 18 个：被问到 **13** 个，**5** 个没有任何问题需要
- 这 5 个里，4 个被约束拉着（category→C3, headquartersAddress→C3, initialRegistrationDate→C4, registeredAs→C3），**1** 个既没有问题要、也没有约束用：corroborationLevel
- 被要求的关系 4 条：@address_history, @alias->entity, @alias->listing, @entity->entity
- 阶段 6 个，产出物到位 6 个

## 没有任何问题需要的字段

category、corroborationLevel、headquartersAddress、initialRegistrationDate、registeredAs

## 无米下锅的问题

- CQ13 Who is the legal parent of this entity? → 缺 parentLei
- CQ14 What is the ownership chain up to the ultimate parent? → 缺 parentLei
- CQ16 What was this entity's address at a given date? → 缺 @address_history
