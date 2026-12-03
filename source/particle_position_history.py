"""Retain chronological positions for trails whose lookback can change."""
import bisect


class Positions:
    def __init__(self, time, position):
        self.times = [time]
        self.positions = [tuple(position)]

    def append(self, time, position):
        if time < self.times[-1]:
            raise ValueError('Trail position history requires forward time')
        if time == self.times[-1]:
            self.positions[-1] = tuple(position)
        else:
            self.times.append(time)
            self.positions.append(tuple(position))

    def at(self, time):
        index = bisect.bisect_right(self.times, time)
        if index == 0:
            return self.positions[0]
        if index == len(self.times):
            return self.positions[-1]
        fraction = (time-self.times[index-1]) / (self.times[index]-self.times[index-1])
        return tuple(a+(b-a)*fraction for a, b in zip(self.positions[index-1], self.positions[index]))
