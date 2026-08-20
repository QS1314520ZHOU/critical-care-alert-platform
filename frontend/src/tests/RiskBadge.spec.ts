import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import RiskBadge from '../components/common/RiskBadge.vue'

describe('RiskBadge component', () => {
  it('renders critical severity badge correctly', () => {
    const wrapper = mount(RiskBadge, {
      props: {
        severity: 'critical'
      }
    })
    expect(wrapper.classes()).toContain('badge-critical')
    expect(wrapper.text()).toContain('极危重')
  })

  it('renders priority badge correctly', () => {
    const wrapper = mount(RiskBadge, {
      props: {
        priority: 'P0'
      }
    })
    expect(wrapper.classes()).toContain('badge-critical')
    expect(wrapper.text()).toContain('P0')
  })

  it('renders status badge correctly', () => {
    const wrapper = mount(RiskBadge, {
      props: {
        status: 'open'
      }
    })
    expect(wrapper.classes()).toContain('badge-critical')
    expect(wrapper.text()).toContain('待签收')
  })
})
