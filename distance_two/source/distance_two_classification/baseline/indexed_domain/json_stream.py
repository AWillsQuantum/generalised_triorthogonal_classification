"""Bounded-memory iteration over top-level JSON objects and their array items."""
import json
from pathlib import Path


class Parser:
    def __init__(self, stream, chunk_size=262144, maximum_value_chars=8388608):
        self.stream = stream
        self.chunk_size = chunk_size
        self.maximum_value_chars = maximum_value_chars
        self.buffer = ''; self.position = 0; self.eof = False
        def invalid_constant(value):
            raise ValueError('Non-finite JSON number: '+value)
        self.decoder = json.JSONDecoder(parse_constant=invalid_constant)

    def fill(self):
        self.buffer = self.buffer[self.position:]; self.position = 0
        addition = self.stream.read(self.chunk_size)
        self.buffer += addition
        if not addition:
            self.eof = True

    def peek(self):
        while True:
            while self.position < len(self.buffer) and self.buffer[self.position] in ' \t\r\n':
                self.position += 1
            if self.position < len(self.buffer):
                return self.buffer[self.position]
            if self.eof:
                return None
            self.fill()

    def expect(self, character):
        if self.peek() != character:
            raise ValueError('Expected JSON delimiter '+repr(character))
        self.position += 1

    def value(self):
        if self.peek() is None:
            raise ValueError('Truncated JSON value')
        while True:
            try:
                value, end = self.decoder.raw_decode(self.buffer, self.position)
            except json.JSONDecodeError:
                if self.eof or len(self.buffer)-self.position > self.maximum_value_chars:
                    raise ValueError('Malformed JSON or an individual value exceeds the configured bound')
                self.fill(); continue
            # A numeric token may end precisely at a read boundary. Require
            # another character or EOF before accepting its decoded prefix.
            if end == len(self.buffer) and not self.eof:
                self.fill(); continue
            if end < len(self.buffer) and self.buffer[end] not in ' \t\r\n,]}:':
                if self.eof or len(self.buffer)-self.position > self.maximum_value_chars:
                    raise ValueError('Invalid JSON value terminator')
                self.fill(); continue
            if end-self.position > self.maximum_value_chars:
                raise ValueError('Individual JSON value exceeds configured bound')
            self.position = end
            return value

    def array(self):
        self.expect('[')
        if self.peek() == ']':
            self.position += 1; return
        while True:
            yield self.value()
            if self.peek() == ']':
                self.position += 1; return
            self.expect(',')
            if self.peek() == ']':
                raise ValueError('Trailing comma in JSON array')

    def end(self):
        if self.peek() is not None:
            raise ValueError('Trailing JSON data')


def object_events(path, **options):
    """Yield ('value',key,value), ('item',key,item), ('end',key,count)."""
    with Path(path).open(encoding='utf-8') as stream:
        parser = Parser(stream, **options)
        parser.expect('{'); seen = set()
        if parser.peek() != '}':
            while True:
                key = parser.value()
                if not isinstance(key, str) or key in seen:
                    raise ValueError('Non-string or duplicate top-level JSON key')
                seen.add(key); parser.expect(':')
                if parser.peek() == '[':
                    count = 0
                    for value in parser.array():
                        yield 'item', key, value; count += 1
                    yield 'end', key, count
                else:
                    yield 'value', key, parser.value()
                if parser.peek() == '}':
                    break
                parser.expect(',')
                if parser.peek() == '}':
                    raise ValueError('Trailing comma in JSON object')
        parser.expect('}'); parser.end()


def array_items(path, **options):
    with Path(path).open(encoding='utf-8') as stream:
        parser = Parser(stream, **options)
        yield from parser.array()
        parser.end()
