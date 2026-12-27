"""Correct legacy descriptive metadata for publication without changing solver results.

Raw reproducibility receipts retain the original solver artifacts. The legacy
frequency row promoted a catalogue reference to site evidence.
Keep this erratum separate from the lossless compression codec.
"""
import json

PREFIX = 'window.NOISE = '


def publication_script(script):
    if not script.startswith(PREFIX):
        return script
    data = json.loads(script[len(PREFIX):].strip().removesuffix(';'))
    for row in data.get('provenance', []):
        if row.get('item') == 'Frequency spectra' and row.get('confidence') != 'estimate':
            row.update(
                value='Spectral templates are not measurements at this site. See per-equipment source levels and site overrides for the actual inputs.',
                source='Shared source-catalog templates and site-specific overrides; a filed model input does not establish an operating-site measurement.',
                confidence='estimate')
            data['provenance_erratum'] = 'The legacy raw solver artifact labels catalogue spectra as measured/confirmed. This publication corrects that descriptive row only; numerical results are unchanged.'
    return PREFIX + json.dumps(data, separators=(',', ':')) + ';\n'
