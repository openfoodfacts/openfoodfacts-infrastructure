"""
Some filters to display differences in check mode for raw tasks.
"""
import difflib


class FilterModule:

    def filters(self):
        return {
            'unified_diff': self.unified_diff,
        }

    def unified_diff(self, current, desired, fromfile='current', tofile='desired'):
        """Return a unified diff between current and desired strings"""
        return "".join(difflib.unified_diff(
            str(current).splitlines(keepends=True),
            str(desired).splitlines(keepends=True),
            fromfile=fromfile,
            tofile=tofile,
        ))
