import shlex
import sys
import unittest
from agent.tools.bash import tool_function


class BashToolTest(unittest.TestCase):
    def test_large_output(self):
        command = shlex.quote(sys.executable) + ' -c ' + shlex.quote('print("x" * 300000); print("END_MARKER")')
        result = tool_function(command)
        self.assertIn('[output clipped]', result)
        self.assertTrue(result.endswith('END_MARKER'))
        self.assertLess(len(result), 31000)

    def test_multiline(self):
        self.assertEqual(tool_function("cat <<'EOF'\nmultiline works\nEOF"), 'multiline works')


if __name__ == '__main__':
    unittest.main()
