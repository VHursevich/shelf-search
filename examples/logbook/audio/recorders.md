# Clock drift between recorders
Two clicks, recorded an hour apart. After aligning the first click, the second is 2304 samples late at 48 kHz. That is a drift of 48 milliseconds over 3600 seconds, or roughly 13.3 parts per million.

To map the slow timeline back to the reference, use both click positions as anchors. Keep the uncorrected track for comparison. An abrupt jump halfway through suggests a dropped buffer instead.
