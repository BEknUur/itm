import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveViewForRole, roleFromClaims, viewsForRole } from '../src/shared/auth/role.ts'

test('roleFromClaims accepts only the operator claim', () => {
  assert.equal(roleFromClaims({ role: 'operator' }), 'operator')
  assert.equal(roleFromClaims({ role: 'customer' }), 'customer')
  assert.equal(roleFromClaims({ role: 'admin' }), 'customer')
  assert.equal(roleFromClaims({}), 'customer')
})

test('operator starts on the operator workspace and has no client tab', () => {
  assert.equal(resolveViewForRole('operator', null), 'operator')
  assert.deepEqual(viewsForRole('operator'), ['operator', 'analytics', 'demo', 'profile'])
})

test('a saved client view cannot carry over to an operator account', () => {
  assert.equal(resolveViewForRole('operator', { role: 'operator', view: 'client' }), 'operator')
})

test('customer accounts cannot open operator-only views from stale selection', () => {
  assert.equal(resolveViewForRole('customer', { role: 'customer', view: 'operator' }), 'client')
  assert.deepEqual(viewsForRole('customer'), ['client', 'profile'])
})
