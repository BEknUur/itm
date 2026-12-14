import test from 'node:test'
import assert from 'node:assert/strict'
import { roleFromClaims } from '../src/shared/auth/role.ts'

test('roleFromClaims accepts only the operator claim', () => {
  assert.equal(roleFromClaims({ role: 'operator' }), 'operator')
  assert.equal(roleFromClaims({ role: 'customer' }), 'customer')
  assert.equal(roleFromClaims({ role: 'admin' }), 'customer')
  assert.equal(roleFromClaims({}), 'customer')
})
