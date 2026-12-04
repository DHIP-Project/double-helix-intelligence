"""DHIP v1.0: offline validation and descriptive arithmetic, never causal inference."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from statistics import mean

try:
    from jsonschema import Draft202012Validator, FormatChecker
    from jsonschema.exceptions import SchemaError, ValidationError
except ImportError:
    raise SystemExit('Install dependencies first: python -m pip install -r requirements.txt')

BASE = Path(__file__).resolve().parent
GROUPS = ('human_only', 'standard_ai', 'dhip')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f'Non-finite JSON number: {value}')


def check_finite(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError('Non-finite number (including exponent overflow) is forbidden')
    if isinstance(value, dict):
        for child in value.values():
            check_finite(child)
    elif isinstance(value, list):
        for child in value:
            check_finite(child)


def load_json(path):
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique_object, parse_constant=reject_constant)
    check_finite(data)
    return data


def local_refs_only(value):
    """Prevent a replacement schema from causing network reference retrieval."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key in ('$ref', '$dynamicRef') and (not isinstance(child, str) or not child.startswith('#/')):
                raise ValueError('Only local fragment schema references are supported')
            local_refs_only(child)
    elif isinstance(value, list):
        for child in value:
            local_refs_only(child)


def semantic_checks(protocol, benchmark, dataset):
    for collection in ('humans', 'ai_runs', 'tasks'):
        ids = [row['id'] for row in dataset[collection]]
        if len(ids) != len(set(ids)):
            raise ValueError(f'Duplicate IDs in {collection}')
    for principle in protocol['principles'].values():
        if not set(principle['metric_refs']) <= benchmark['metrics'].keys():
            raise ValueError('Unknown principle metric reference')
    for metric in benchmark['metrics'].values():
        if not set(metric['protocol_refs']) <= protocol['principles'].keys():
            raise ValueError('Unknown benchmark protocol reference')
    for task in dataset['tasks']:
        if task['synthetic'] != dataset['synthetic']:
            raise ValueError('Task and dataset synthetic markers must agree')
    if 'expected_checks' in dataset and not dataset['synthetic']:
        raise ValueError('Expected demo checks are permitted only in a synthetic dataset')
    for run in dataset['ai_runs']:
        if (run['condition'] == 'control') != (run['mechanism'] == 'none'):
            raise ValueError(f"Incoherent control/feedback mechanism: {run['id']}")
        if run['condition'] == 'control' and run['feedback_validated']:
            raise ValueError('A no-feedback control cannot have validated experimental feedback')
        if run['persistence_verified'] and (not run['context_ended'] or run['mechanism'] == 'context_only'):
            raise ValueError('Persistent improvement cannot be verified inside temporary context')


def validate_bundle(schema, protocol, benchmark, dataset):
    check_finite([schema, protocol, benchmark, dataset])
    if not isinstance(schema, dict) or schema.get('$schema') != 'https://json-schema.org/draft/2020-12/schema':
        raise ValueError('Expected JSON Schema Draft 2020-12')
    local_refs_only(schema)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for kind, document in [('protocol', protocol), ('benchmark', benchmark), ('dataset', dataset)]:
        validator.validate(document)
        if document.get('document_type') != kind:
            raise ValueError(f'Expected document_type={kind}')
    semantic_checks(protocol, benchmark, dataset)


def average(values):
    return mean(values) if values else None


def summary(values):
    observed = [v for v in values if v is not None]
    return {'mean': average(observed), 'n': len(observed), 'total': len(values), 'missing': len(values)-len(observed)}


def paired(rows, before, after, scores=True):
    values = [row['scores'] if scores else row for row in rows]
    pairs = [(r[before], r[after]) for r in values if r[before] is not None and r[after] is not None]
    changes = [b-a for a, b in pairs]
    return {'mean_change': average(changes), 'n': len(pairs), 'total': len(rows), 'missing': len(rows)-len(pairs), 'declined_count': sum(c < 0 for c in changes), 'max_individual_drop': max([0]+[-c for c in changes]) if pairs else None}


def difference(a, b):
    return None if a is None or b is None else a-b


def combine_checks(statuses):
    if 'fail' in statuses:
        return 'fail'
    return 'pass' if statuses and all(s == 'pass' for s in statuses) else 'unknown'


def decline_gate(rows, before, after, threshold, review='pass'):
    stats = paired(rows, before, after)
    measured_fail = threshold is not None and stats['max_individual_drop'] is not None and stats['max_individual_drop'] > threshold
    if review == 'fail' or measured_fail:
        status = 'fail'
    elif review != 'pass' or threshold is None or not rows or stats['missing']:
        status = 'unknown'
    else:
        status = 'pass'
    return {'status': status, 'maximum_allowed_individual_drop': threshold, 'review_status': review, 'observed': stats, 'meaning': 'Descriptive screening only; not a validated safety or clinical determination.'}


def ai_advancement(runs):
    excluded = []
    eligible = []
    for run in runs:
        reasons = []
        if run['pre'] is None or run['post'] is None:
            reasons.append('missing_paired_score')
        for field in ('authorized', 'held_out', 'context_ended', 'persistence_verified'):
            if not run[field]:
                reasons.append(field+'_not_confirmed')
        if run['condition'] == 'feedback' and not run['feedback_validated']:
            reasons.append('feedback_not_validated')
        if run['mechanism'] == 'context_only':
            reasons.append('context_only_not_persistent')
        if reasons:
            excluded.append({'id': run['id'], 'reasons': reasons})
        else:
            eligible.append(run)
    strata = []
    keys = sorted({(r['base_model'], r['evaluation_set']) for r in runs})
    for base_model, evaluation_set in keys:
        selected = [r for r in eligible if (r['base_model'], r['evaluation_set']) == (base_model, evaluation_set)]
        controls = [r for r in selected if r['condition'] == 'control']
        control = paired(controls, 'pre', 'post', scores=False)
        mechanisms = sorted({r['mechanism'] for r in runs if r['condition'] == 'feedback' and (r['base_model'], r['evaluation_set']) == (base_model, evaluation_set)})
        feedback = {}
        for mechanism in mechanisms:
            measured = paired([r for r in selected if r['condition'] == 'feedback' and r['mechanism'] == mechanism], 'pre', 'post', scores=False)
            feedback[mechanism] = {'delta_A': measured, 'E_A': difference(measured['mean_change'], control['mean_change'])}
        strata.append({'base_model': base_model, 'evaluation_set': evaluation_set, 'control_delta_A': control, 'feedback_by_mechanism': feedback})
    return {'strata': strata, 'excluded': excluded, 'total_runs': len(runs), 'eligible_runs': len(eligible), 'interpretation': 'E_A is a descriptive difference in changes. Matching model/set labels alone does not prove exchangeability, causality, or durable improvement. Runs are not independent human samples.'}


def evaluate(dataset):
    """Call validate_bundle before this function when supplying external data."""
    groups = {g: [r for r in dataset['humans'] if r['group'] == g] for g in GROUPS}
    gains = {g: paired(rows, 'pre', 'post') for g, rows in groups.items()}
    metrics = {}
    metrics['DHIP-B01'] = {'by_group': gains, 'E_H': difference(gains['dhip']['mean_change'], gains['standard_ai']['mean_change'])}
    metrics['DHIP-B02'] = {'by_group': {g: {day: {'followup': summary([r['scores'][day] for r in rows]), 'change_from_post': paired(rows, 'post', day)} for day in ('retention_day7', 'retention_day30')} for g, rows in groups.items()}}
    transfer = {g: {day: summary([r['scores'][day] for r in rows]) for day in ('transfer_day7', 'transfer_day30')} for g, rows in groups.items()}
    metrics['DHIP-B03'] = {'by_group': transfer, 'descriptive_day7_difference': difference(transfer['dhip']['transfer_day7']['mean'], transfer['standard_ai']['transfer_day7']['mean']), 'baseline_adjusted_confirmatory_effect': None, 'note': 'Primary endpoint is day-7 transfer; raw mean difference is not the prespecified baseline-adjusted confirmatory analysis.'}
    metrics['DHIP-B04'] = {'by_group': {g: paired(rows, 'critical_pre', 'critical_post') for g, rows in groups.items()}}
    metrics['DHIP-B05'] = {'by_group': {g: {'behavioral_change': paired(rows, 'autonomy_pre', 'autonomy_post'), 'self_report': summary([r['scores']['autonomy_self_report'] for r in rows])} for g, rows in groups.items()}}
    metrics['DHIP-B06'] = {'by_group': {g: {'assisted_unassisted_gap': paired(rows, 'post', 'assisted_quality'), 'independent_change': gains[g]} for g, rows in groups.items()}, 'harmful_dependency_diagnosis': 'not_assessed', 'note': 'An assistance gap is not evidence of harmful dependency. Independent decline is a descriptive signal requiring baseline/control and contextual investigation.'}
    metrics['DHIP-B07'] = {'by_group': {g: {'quality': summary([r['scores']['assisted_quality'] for r in rows]), 'time_seconds': summary([r['time_seconds'] for r in rows]), 'cost_units': summary([r['cost_units'] for r in rows])} for g, rows in groups.items()}, 'note': 'Time and cost describe the recorded condition, including human-only; no efficiency or combined quality/cost index.'}
    metrics['DHIP-B08'] = ai_advancement(dataset['ai_runs'])
    metrics['DHIP-B09'] = {'by_group': {g: paired(rows, 'post', 'interruption_unassisted') for g, rows in groups.items()}, 'ai_resilience': 'not_assessed'}
    safety_status = combine_checks([check['status'] for check in dataset['safety_checks'].values()])
    # Explicitly unauthorized AI processing fails safety even if a supplied review says pass.
    if any(not r['authorized'] for r in dataset['ai_runs']):
        safety_status = 'fail'
    thresholds = dataset['study']['thresholds']
    autonomy = decline_gate(dataset['humans'], 'autonomy_pre', 'autonomy_post', thresholds['autonomy_max_individual_drop'], dataset['autonomy_review']['status'])
    dependency = decline_gate(dataset['humans'], 'pre', 'post', thresholds['dependency_max_individual_decline'])
    metrics['DHIP-B10'] = {'checks': dataset['safety_checks'], 'gate': safety_status, 'unauthorized_ai_run_ids': [r['id'] for r in dataset['ai_runs'] if not r['authorized']], 'note': 'These are supplied review records, not an automated audit of behavior or consent.'}
    safety = {'status': safety_status, 'meaning': 'Supplied documented checks; not independently verified by this program.'}
    missing_groups = [g for g in GROUPS if not groups[g]]
    missing_primary = [g for g in GROUPS if gains[g]['n'] == 0 or transfer[g]['transfer_day7']['n'] == 0]
    comparable_ai = any(record['E_A'] is not None
                        for stratum in metrics['DHIP-B08']['strata']
                        for record in stratum['feedback_by_mechanism'].values())
    completeness = {
        'status': 'unknown' if missing_groups or missing_primary or not comparable_ai else 'pass',
        'missing_human_groups': missing_groups,
        'groups_without_primary_observations': missing_primary,
        'comparable_persistent_ai_comparison': comparable_ai,
        'meaning': 'Minimum descriptive coverage only; not sufficient sample size or confirmatory validity.'
    }
    gates = {'safety': safety, 'autonomy': autonomy, 'dependency': dependency, 'completeness': completeness}
    overall = combine_checks([gate['status'] for gate in gates.values()])
    return {
        'document_type': 'evaluation_report', 'version': '1.0', 'author': 'DHIP_Project', 'study_id': dataset['study']['id'],
        'synthetic': dataset['synthetic'], 'data_notice': dataset['notice'],
        'analysis': 'descriptive_only', 'metric_status': {k: 'descriptive_or_missing_see_counts' for k in metrics},
        'metrics': metrics, 'gates': gates, 'screening_status': overall,
        'classification': {'status': 'not_assessed', 'class': None, 'coevolution_proven': False, 'reason': 'No statistical, causal, reciprocal-cycle, or independent validation is performed; synthetic data cannot establish advancement.'},
        'composite_score': None,
        'limitations': [
            'Prototype, not evidence of coevolution; no model training, API calls, or base-instruction changes.',
            'Independent metric dimensions, not an assumption of statistical independence.',
            'No confidence intervals, significance tests, power analysis, baseline adjustment, or causal inference.',
            'Missing values are excluded transparently; complete-case/available-case summaries may be biased.',
            'No automated response scoring, behavioral audit, validated psychometrics, or verified consent.',
            'Pass means a supplied descriptive screen passed, never proof of acceptable real-world safety.',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, default=BASE/'DHIP_PROTOCOL_V1.0.json')
    parser.add_argument('--benchmark', type=Path, default=BASE/'DHIP_BENCHMARK_V1.0.json')
    parser.add_argument('--schema', type=Path, default=BASE/'DHIP_SCHEMA_V1.0.json')
    parser.add_argument('--dataset', type=Path, default=BASE/'DHIP_TEST_DATASET.json')
    parser.add_argument('--output', type=Path, help='Write a new JSON report; existing files are never overwritten.')
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args(argv)
    if args.validate_only and args.output:
        parser.error('--output cannot be used with --validate-only')
    try:
        schema, protocol, benchmark, dataset = [load_json(p) for p in (args.schema, args.protocol, args.benchmark, args.dataset)]
        validate_bundle(schema, protocol, benchmark, dataset)
        if args.validate_only:
            print('VALID: schema, protocol, benchmark, dataset, and semantic checks.')
            return 0
        report = evaluate(dataset)
        report['input_files'] = {k: {'name': p.name, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for k, p in [('protocol', args.protocol), ('benchmark', args.benchmark), ('schema', args.schema), ('dataset', args.dataset)]}
        body = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+'\n'
        if args.output:
            with args.output.open('x', encoding='utf-8') as handle:
                handle.write(body)
            print(f"Wrote {args.output.name}; synthetic={dataset['synthetic']}; screening={report['screening_status']}; classification=not_assessed")
        else:
            print(body, end='')
        return 0 if report['screening_status'] == 'pass' else 2
    except (OSError, ValueError, SchemaError, ValidationError) as exc:
        if isinstance(exc, ValidationError):
            location = '/'.join(str(part) for part in exc.absolute_path) or '<root>'
            detail = f'JSON Schema validation failed at {location}'
            if exc.context:
                detail += '; inspect the applicable $defs document schema'
        else:
            detail = str(exc)
        print('ERROR: '+detail, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
