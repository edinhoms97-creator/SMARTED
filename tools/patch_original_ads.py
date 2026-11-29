#!/usr/bin/env python3
"""Prepare ad-only Python replacements for the original bootstrap addon.

Does not write or sign an APK. Fail closed on unexpected source structure.
The native AdMob blocker must be implemented and audited separately.
"""
import ast
from pathlib import Path

TAG = 'https://vast.yomeno.xyz/vast?spot_id=1508180'
AD_CODE_ID = '474056'
AD_CODE_NAME = 'SMARTED'
TEMPLATE = Path(__file__).parent / 'patches/original_vast.py'


def functions(source):
    tree = ast.parse(source)
    found = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name in found:
                raise ValueError('duplicate function: ' + node.name)
            found[node.name] = node
    return found


def replace_functions(source, replacements):
    nodes, lines = functions(source), source.splitlines(keepends=True)
    for name in sorted(replacements, key=lambda n: nodes[n].lineno, reverse=True):
        node = nodes[name]
        if node.decorator_list:
            raise ValueError('decorated function cannot be replaced: ' + name)
        lines[node.lineno-1:node.end_lineno] = [replacements[name] + '\n']
    result = ''.join(lines)
    ast.parse(result)
    return result


def patch_vast(source):
    template = TEMPLATE.read_text(encoding='utf-8')
    nodes = functions(template)
    names = ('tag_configurada', 'disparar', 'reproduzir', 'exibir')
    replacements = {name: ast.get_source_segment(template, nodes[name]) for name in names}
    result = replace_functions(source, replacements)
    nodes = functions(result)
    func = nodes['_candidatos_restauracao']
    returns = [node for node in ast.walk(func) if isinstance(node, ast.Return)
               and isinstance(node.value, ast.Name) and node.value.id == 'saida']
    if len(returns) != 1:
        raise ValueError('unexpected restoration candidates')
    lines = result.splitlines(keepends=True)
    line = returns[0].lineno - 1
    if lines[line].strip() != 'return saida':
        raise ValueError('unexpected restoration return')
    indentation = lines[line][:len(lines[line]) - len(lines[line].lstrip())]
    lines[line] = indentation + "return [x for x in saida if not x.lower().startswith('plugin://')]\n"
    result = ''.join(lines) + '\n# Spot metadata (panel reference; not credentials).\nVAST_AD_CODE_ID = "474056"\nVAST_AD_CODE_NAME = "SMARTED"\n'
    ast.parse(result)
    return result


def patch_routing(source):
    nodes = functions(source)
    guards = {
        'motor_anuncio': ("    # Temporary test mode: VAST only, on every Android device.\n"
                          "    return (MOTOR_VAST, 'Modo de teste: somente VAST')\n"),
        'tocar_anuncio': ("    # Never invoke the native AdMob activity or fall back to it in this test.\n"
                           "    if not android() or atividade == ATIVIDADE_ABERTURA:\n"
                           "        return False\n"
                           "    return tocar_anuncio_de_video(log)\n"),
    }
    lines = source.splitlines(keepends=True)
    for name in sorted(guards, key=lambda key: nodes[key].lineno, reverse=True):
        node = nodes[name]
        expected_args = {'motor_anuncio': ['agora'], 'tocar_anuncio': ['atividade', 'log', 'uri']}[name]
        if [arg.arg for arg in node.args.args] != expected_args:
            raise ValueError('unexpected ad routing signature: ' + name)
        index = node.body[0].lineno - 1
        if isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
            index = node.body[0].end_lineno
        lines.insert(index, guards[name])
    result = ''.join(lines)
    ast.parse(result)
    return result
