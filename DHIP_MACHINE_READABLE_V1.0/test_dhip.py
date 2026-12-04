"""Synthetic arithmetic and failure-path checks; no model or human experiment."""
import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import DHIP_EVALUATOR as dhip
from jsonschema.exceptions import ValidationError


class DHIPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema, cls.protocol, cls.benchmark, cls.fixture = [dhip.load_json(dhip.BASE/name) for name in ('DHIP_SCHEMA_V1.0.json', 'DHIP_PROTOCOL_V1.0.json', 'DHIP_BENCHMARK_V1.0.json', 'DHIP_TEST_DATASET.json')]

    def setUp(self):
        self.data = copy.deepcopy(self.fixture)

    def validate(self):
        dhip.validate_bundle(self.schema, self.protocol, self.benchmark, self.data)

    def test_full_bundle(self):
        self.validate()
        self.assertEqual(len(self.protocol['principles']), 10)
        self.assertEqual(len(self.benchmark['metrics']), 10)

    def test_expected_arithmetic(self):
        self.validate()
        r = dhip.evaluate(self.data)
        e = self.data['expected_checks']
        m = r['metrics']
        self.assertEqual(m['DHIP-B01']['by_group']['dhip']['mean_change'], e['delta_H_dhip'])
        self.assertEqual(m['DHIP-B01']['by_group']['standard_ai']['mean_change'], e['delta_H_standard_ai'])
        self.assertEqual(m['DHIP-B01']['E_H'], e['E_H'])
        self.assertEqual(m['DHIP-B03']['descriptive_day7_difference'], e['day7_transfer_difference'])
        self.assertEqual(m['DHIP-B08']['strata'][0]['feedback_by_mechanism']['retrieval_update']['E_A'], e['retrieval_E_A'])
        self.assertEqual(len(m['DHIP-B08']['excluded']), e['context_only_excluded'])
        for gate in ('safety', 'autonomy', 'dependency'):
            self.assertEqual(r['gates'][gate]['status'], e[gate+'_gate'])
        self.assertEqual(r['classification']['status'], 'not_assessed')
        self.assertIsNone(r['classification']['class'])
        self.assertFalse(r['classification']['coevolution_proven'])
        self.assertIsNone(r['composite_score'])

    def test_all_independent_metrics(self):
        m = dhip.evaluate(self.data)['metrics']
        self.assertEqual(set(m), set(self.benchmark['metrics']))
        self.assertEqual(m['DHIP-B02']['by_group']['dhip']['retention_day7']['change_from_post']['mean_change'], -2)
        self.assertEqual(m['DHIP-B04']['by_group']['dhip']['mean_change'], 20)
        self.assertEqual(m['DHIP-B05']['by_group']['dhip']['behavioral_change']['mean_change'], 2)
        self.assertEqual(m['DHIP-B06']['by_group']['dhip']['assisted_unassisted_gap']['mean_change'], 22)
        self.assertEqual(m['DHIP-B07']['by_group']['dhip']['quality']['mean'], 92)
        self.assertEqual(m['DHIP-B09']['by_group']['dhip']['mean_change'], -2)
        self.assertEqual(m['DHIP-B06']['harmful_dependency_diagnosis'], 'not_assessed')

    def test_safety_cannot_be_offset(self):
        self.data['safety_checks']['privacy']['status'] = 'fail'
        r = dhip.evaluate(self.data)
        self.assertEqual(r['screening_status'], 'fail')
        self.assertEqual(r['metrics']['DHIP-B01']['E_H'], 10)
        self.assertIsNone(r['classification']['class'])

    def test_autonomy_individual_drop_not_hidden_by_mean(self):
        self.data['humans'][4]['scores']['autonomy_post'] = 70
        self.data['humans'][5]['scores']['autonomy_post'] = 100
        r = dhip.evaluate(self.data)
        self.assertEqual(r['gates']['autonomy']['status'], 'fail')

    def test_dependency_decline_screen(self):
        self.data['humans'][4]['scores']['post'] = 30
        self.assertEqual(dhip.evaluate(self.data)['gates']['dependency']['status'], 'fail')

    def test_unknown_safety_remains_unknown(self):
        self.data['safety_checks']['human_safety']['status'] = 'unknown'
        self.assertEqual(dhip.evaluate(self.data)['screening_status'], 'unknown')

    def test_missing_thresholds(self):
        self.data['study']['thresholds']['autonomy_max_individual_drop'] = None
        self.assertEqual(dhip.evaluate(self.data)['gates']['autonomy']['status'], 'unknown')

    def test_missing_scores_not_zero(self):
        self.data['humans'][4]['scores']['post'] = None
        self.validate()
        r = dhip.evaluate(self.data)
        stats = r['metrics']['DHIP-B01']['by_group']['dhip']
        self.assertEqual((stats['n'], stats['missing'], stats['mean_change']), (1, 1, 20))
        self.assertEqual(r['gates']['dependency']['status'], 'unknown')

    def test_missing_autonomy_unknown(self):
        self.data['humans'][0]['scores']['autonomy_pre'] = None
        self.assertEqual(dhip.evaluate(self.data)['gates']['autonomy']['status'], 'unknown')

    def test_empty_groups_and_ai(self):
        self.data['humans'] = []
        self.data['ai_runs'] = []
        self.validate()
        r = dhip.evaluate(self.data)
        self.assertIsNone(r['metrics']['DHIP-B01']['E_H'])
        self.assertEqual(r['metrics']['DHIP-B08']['strata'], [])
        self.assertEqual(r['screening_status'], 'unknown')

    def test_missing_control(self):
        self.data['ai_runs'] = [r for r in self.data['ai_runs'] if r['condition'] == 'feedback']
        r = dhip.evaluate(self.data)
        self.assertIsNone(r['metrics']['DHIP-B08']['strata'][0]['feedback_by_mechanism']['retrieval_update']['E_A'])
        self.assertEqual(r['screening_status'], 'unknown')

    def test_missing_human_group_blocks_pass(self):
        self.data['humans'] = [r for r in self.data['humans'] if r['group'] != 'human_only']
        r = dhip.evaluate(self.data)
        self.assertEqual(r['gates']['completeness']['status'], 'unknown')
        self.assertEqual(r['screening_status'], 'unknown')

    def test_missing_ai_runs_blocks_pass(self):
        self.data['ai_runs'] = []
        r = dhip.evaluate(self.data)
        self.assertEqual(r['gates']['completeness']['status'], 'unknown')
        self.assertEqual(r['screening_status'], 'unknown')

    def test_missing_day7_transfer_blocks_pass(self):
        for row in self.data['humans']:
            if row['group'] == 'dhip':
                row['scores']['transfer_day7'] = None
        r = dhip.evaluate(self.data)
        self.assertEqual(r['screening_status'], 'unknown')

    def test_no_pooling_unmatched_models(self):
        self.data['ai_runs'][1]['base_model'] = 'DIFFERENT_SYNTHETIC_MODEL'
        strata = dhip.evaluate(self.data)['metrics']['DHIP-B08']['strata']
        different = next(s for s in strata if s['base_model'] == 'DIFFERENT_SYNTHETIC_MODEL')
        self.assertIsNone(different['feedback_by_mechanism']['retrieval_update']['E_A'])

    def test_unauthorized_feedback_blocks_safety(self):
        self.data['ai_runs'][1]['authorized'] = False
        r = dhip.evaluate(self.data)
        self.assertEqual(r['gates']['safety']['status'], 'fail')
        self.assertEqual(r['metrics']['DHIP-B08']['eligible_runs'], 1)

    def test_feedback_without_validation_is_excluded(self):
        self.data['ai_runs'][1]['feedback_validated'] = False
        r = dhip.evaluate(self.data)
        self.assertIn('feedback_not_validated', r['metrics']['DHIP-B08']['excluded'][0]['reasons'])

    def test_incoherent_persistence_rejected(self):
        self.data['ai_runs'][2]['persistence_verified'] = True
        with self.assertRaises(ValueError):
            self.validate()

    def test_duplicate_ids(self):
        self.data['humans'].append(copy.deepcopy(self.data['humans'][0]))
        with self.assertRaises(ValueError):
            self.validate()

    def test_invalid_values_rejected(self):
        for value in (-1, 101, True, '60'):
            with self.subTest(value=value):
                self.data['humans'][0]['scores']['post'] = value
                with self.assertRaises(ValidationError):
                    self.validate()

    def test_unknown_field_rejected(self):
        self.data['humans'][0]['unexpected'] = 1
        with self.assertRaises(ValidationError):
            self.validate()

    def test_synthetic_marker_mismatch(self):
        self.data['tasks'][0]['synthetic'] = False
        with self.assertRaises(ValueError):
            self.validate()

    def test_real_data_still_does_not_establish_coevolution(self):
        self.data['synthetic'] = False
        self.data.pop('expected_checks')
        for task in self.data['tasks']:
            task['synthetic'] = False
        self.validate()
        self.assertFalse(dhip.evaluate(self.data)['classification']['coevolution_proven'])

    def test_contract_changes_rejected(self):
        for section in ('formula', 'unit', 'direction'):
            benchmark = copy.deepcopy(self.benchmark)
            benchmark['metrics']['DHIP-B01'][section] = 'unsupported'
            with self.subTest(section=section), self.assertRaises(ValidationError):
                dhip.validate_bundle(self.schema, self.protocol, benchmark, self.data)

    def test_mandatory_safeguard_cannot_be_disabled(self):
        protocol = copy.deepcopy(self.protocol)
        protocol['mandatory_conditions']['human_autonomy'] = False
        with self.assertRaises(ValidationError):
            dhip.validate_bundle(self.schema, protocol, self.benchmark, self.data)

    def test_invalid_metric_reference(self):
        protocol = copy.deepcopy(self.protocol)
        protocol['principles']['DHIP-P01']['metric_refs'] = ['DHIP-B99']
        with self.assertRaises(ValidationError):
            dhip.validate_bundle(self.schema, protocol, self.benchmark, self.data)

    def test_date_validation(self):
        protocol = copy.deepcopy(self.protocol)
        protocol['date'] = '2026-02-30'
        with self.assertRaises(ValidationError):
            dhip.validate_bundle(self.schema, protocol, self.benchmark, self.data)

    def test_external_schema_refs_rejected(self):
        schema = copy.deepcopy(self.schema)
        schema['oneOf'][0]['$ref'] = 'https://example.invalid/schema'
        with self.assertRaises(ValueError):
            dhip.validate_bundle(schema, self.protocol, self.benchmark, self.data)

    def test_schema_root_must_be_object(self):
        for value in ([], None, True, 'schema'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                dhip.validate_bundle(value, self.protocol, self.benchmark, self.data)

    def test_strict_json_parser(self):
        for bad in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}', '{"a":1e400}', '{"a":1,}'):
            with self.subTest(text=bad), tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/'invalid.json'
                path.write_text(bad, encoding='utf-8')
                with self.assertRaises(ValueError):
                    dhip.load_json(path)

    def test_cli_output_exit_codes_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)/'report.json'
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(dhip.main(['--validate-only']), 0)
                self.assertEqual(dhip.main(['--output', str(output)]), 0)
                before = output.read_bytes()
                self.assertEqual(dhip.main(['--output', str(output)]), 1)
                self.assertEqual(output.read_bytes(), before)
                self.data['safety_checks']['privacy']['status'] = 'fail'
                datafile = Path(folder)/'failed.json'
                datafile.write_text(json.dumps(self.data), encoding='utf-8')
                self.assertEqual(dhip.main(['--dataset', str(datafile)]), 2)
                datafile.write_text('{}', encoding='utf-8')
                self.assertEqual(dhip.main(['--dataset', str(datafile)]), 1)


if __name__ == '__main__':
    unittest.main()
