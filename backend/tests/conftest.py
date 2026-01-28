"""
Pytest configuration for backend tests.

Adds the src directory to the Python path to allow imports.
Mocks external dependencies like pybatfish.
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock

# Add the backend/src directory to Python path
backend_dir = Path(__file__).parent.parent
src_dir = backend_dir / "src"
sys.path.insert(0, str(backend_dir))

# Mock pybatfish modules before importing any src modules
# This allows tests to run without pybatfish being installed
mock_pybatfish = MagicMock()
mock_pybatfish.client = MagicMock()
mock_pybatfish.client.session = MagicMock()
mock_pybatfish.client.session.Session = MagicMock()
mock_pybatfish.datamodel = MagicMock()
mock_pybatfish.datamodel.HeaderConstraints = MagicMock()
mock_pybatfish.datamodel.flow = MagicMock()
mock_pybatfish.datamodel.flow.PathConstraints = MagicMock()
mock_pybatfish.exception = MagicMock()
mock_pybatfish.exception.BatfishException = Exception

sys.modules['pybatfish'] = mock_pybatfish
sys.modules['pybatfish.client'] = mock_pybatfish.client
sys.modules['pybatfish.client.session'] = mock_pybatfish.client.session
sys.modules['pybatfish.datamodel'] = mock_pybatfish.datamodel
sys.modules['pybatfish.datamodel.flow'] = mock_pybatfish.datamodel.flow
sys.modules['pybatfish.exception'] = mock_pybatfish.exception
