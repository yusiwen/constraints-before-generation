"""The batch-0 base: an ontology small enough to check by reading it.

Five constraint kinds, one of each, because the book's claim is about the
*kind* of guarantee a contract layer buys, not about how many rules you can pile
up. Everything here is standard library only: the base has to run in the flake's
bare python3, and a reader must be able to audit it in one sitting.
"""
