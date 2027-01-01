"""Local-only DKS discovery through an operator's existing Codex MCP connection.

Keep the transport out of the web process. No OAuth material is read, stored,
or accepted from a mission, report or web request.
"""
import itertools
import json
import queue
import subprocess
import threading
from contextlib import contextmanager

READS = frozenset({
    'list_missions', 'get_mission', 'inspect_mission_map', 'check_mission', 'get_route_timing',
    'review_mission_design', 'get_trigger_graph', 'get_mission_timeline',
    'get_mission_links', 'list_mission_files', 'get_group', 'get_design',
    'get_mission_plan_options', 'check_design', 'get_flight_plan',
    'get_planning_context', 'list_designs', 'get_course', 'list_courses', 'get_kneeboard',
})


class DKSError(RuntimeError):
    pass


class Connection:
    def __init__(self, process):
        self.proc = process
        self.ids = itertools.count(1)
        self.messages = queue.SimpleQueue()
        threading.Thread(target=self._receive, daemon=True).start()
        self.rpc('initialize', {'clientInfo': {'name': 'simteam_inspector',
                    'title': 'SimTeam Mission Inspector', 'version': '1.0'},
                    'capabilities': {'experimentalApi': True}})
        self._send({'method': 'initialized', 'params': {}})
        self.thread = self.rpc('thread/start', {'ephemeral': True, 'sandbox': 'read-only'})['thread']['id']
        options = {'serverName': 'dks', 'threadId': self.thread}
        while True:
            result = self.rpc('mcpServerStatus/list', options)
            for server in result['data']:
                if server['name'] == 'dks':
                    if server['authStatus'].lower() != 'oauth' or not server['tools']:
                        raise DKSError('Connect DKS using codex mcp login dks, then retry.')
                    self.tools = server['tools']
                    self.version = (server.get('serverInfo') or {}).get('version')
                    return
            if not result.get('nextCursor'):
                raise DKSError('No configured DKS server named dks.')
            options['cursor'] = result['nextCursor']

    def _receive(self):
        try:
            for line in self.proc.stdout:
                self.messages.put(json.loads(line))
        finally:
            self.messages.put(None)

    def _send(self, message):
        print(json.dumps(dict(jsonrpc='2.0', **message)), file=self.proc.stdin, flush=True)

    def rpc(self, method, params):
        key = next(self.ids)
        self._send(dict(id=key, method=method, params=params))
        while True:
            try:
                msg = self.messages.get(timeout=60)
            except queue.Empty:
                raise DKSError('DKS response timed out. Verify its state before retrying.')
            if msg is None:
                raise DKSError('Codex closed the MCP connection.')
            if msg.get('method') and 'id' in msg:
                raise DKSError('An interactive authorization is required in Codex.')
            if msg.get('id') == key:
                if 'error' in msg:
                    raise DKSError(str(msg['error'].get('message', 'MCP error'))[:250])
                return msg['result']

    def _invoke(self, tool, arguments):
        if tool not in READS | {'request_mission_miz_upload', 'import_mission_miz', 'create_package_from_mission'}:
            raise DKSError('Tool outside the scope of the local DKS workflow.')
        result = self.rpc('mcpServer/tool/call', dict(threadId=self.thread, server='dks',
                                                    tool=tool, arguments=arguments))
        value = result.get('structuredContent')
        if value is None:
            value = next((c.get('text', '') for c in result.get('content', []) if c.get('type') == 'text'), '')
        if result.get('isError'):
            raise DKSError(f'{tool} failed: {str(value)[:180]}')
        if isinstance(value, str):
            value = json.loads(value)
        if not isinstance(value, dict):
            raise DKSError('Unexpected result from ' + tool)
        return value

    def read(self, tool, **arguments):
        if tool not in READS or not (self.tools.get(tool, {}).get('annotations') or {}).get('readOnlyHint'):
            raise DKSError(f'{tool} unavailable for read-only use.')
        return self._invoke(tool, arguments)


@contextmanager
def connect():
    with subprocess.Popen(['codex', 'app-server'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as proc:
        try:
            yield Connection(proc)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
