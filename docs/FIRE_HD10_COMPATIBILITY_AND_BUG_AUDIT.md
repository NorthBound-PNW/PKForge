undefined

### SpriteService low-memory generation fencing

- The general SpriteService cache had a race not covered by the original memory-trim work: an in-flight sprite/ball/version/Showdown/BDSP decode could finish after Android reported memory pressure and insert its bitmap into the just-cleared cache. The cache now advances a generation on trim, and every asynchronous insertion checks that generation. Pre-trim results are disposed instead of retained. The separate Showdown icon-sheet cache is generation-fenced too, including waiter handling, so a pre-trim sheet cannot reappear after the trim callback.
