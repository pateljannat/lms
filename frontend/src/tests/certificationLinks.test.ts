/**
 * The lesson header ends with the certificate's next step, or with nothing: an empty box there took
 * a gap, so the header's last button sat 8px in from the student view bar's above it.
 */
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const certification = vi.hoisted(() => ({ data: null as any }))

vi.mock('frappe-ui', () => ({
	createResource: () => certification,
	Button: { template: '<button><slot /></button>' },
}))

import CertificationLinks from '@/components/CertificationLinks.vue'

const mountLinks = (data: any) => {
	certification.data = data
	return mount(CertificationLinks, {
		props: { courseName: 'fire-alarm' },
		global: {
			provide: { $user: { data: { is_student: true } } },
			mocks: { __: (globalThis as any).__ },
		},
	})
}

describe('Certificate links in the lesson header', () => {
	it('render nothing for an enrolled learner with no step to take', () => {
		const wrapper = mountLinks({ membership: { purchased_certificate: 0 } })
		expect(wrapper.html()).toBe('<!--v-if-->')
	})

	it('offer to buy a paid certificate', () => {
		const wrapper = mountLinks({
			paid_certificate: 1,
			membership: { purchased_certificate: 0 },
		})
		expect(wrapper.text()).toBe('Buy certificate')
	})

	it('offer to book an evaluation', () => {
		const wrapper = mountLinks({ can_book_evaluation: 1, membership: {} })
		expect(wrapper.text()).toBe('Book evaluation')
	})
})
