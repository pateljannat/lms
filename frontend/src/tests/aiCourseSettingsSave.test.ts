/**
 * The AI course's own settings change the course form's copy, so the page's Save button saves them
 * and leaving asks about them, like every other setting.
 */
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { reactive } from 'vue'

const call = vi.hoisted(() => vi.fn())
const form = vi.hoisted(() => ({ resource: { doc: null as any }, markDirty: vi.fn() }))

vi.mock('frappe-ui', () => ({ call, FormControl: { template: '<input />' } }))
vi.mock('@/composables/useRecordForm', () => ({ injectCourseForm: () => form }))
vi.mock('@/pages/Courses/CourseForm.vue', () => ({ default: { template: '<div><slot /></div>' } }))
vi.mock('@/components/InlineEdit/SettingsGroup.vue', () => ({
	default: { template: '<div><slot /></div>' },
}))
vi.mock('@/components/InlineEdit/SettingRow.vue', () => ({
	default: { template: '<div><slot name="control" /></div>' },
}))
vi.mock('@/components/InlineEdit/SettingField.vue', () => ({
	default: {
		props: ['label', 'modelValue', 'options', 'type', 'summary'],
		emits: ['update:modelValue'],
		template:
			'<select :data-label="label" :value="modelValue" @change="$emit(\'update:modelValue\', $event.target.value)"><option v-for="o in options || []" :key="o.value" :value="o.value">{{ o.label }}</option></select>',
	},
}))
vi.mock('@/components/InlineEdit/SettingLink.vue', () => ({
	default: {
		props: ['label', 'modelValue', 'doctype', 'summary', 'placeholder'],
		emits: ['update:modelValue'],
		template:
			'<button :data-label="label" @click="$emit(\'update:modelValue\', \'ERPNext\')">{{ label }}</button>',
	},
}))
vi.mock('@/components/InlineEdit/SettingSwitch.vue', () => ({
	default: {
		props: ['label', 'modelValue'],
		emits: ['update:modelValue'],
		template:
			'<button :data-label="label" @click="$emit(\'update:modelValue\', !modelValue)">{{ label }}</button>',
	},
}))

import AICourseSettings from '@/components/Courses/AICourseSettings.vue'

describe('Settings of an AI course', () => {
	it('mark the form changed and save nothing on their own', async () => {
		form.resource.doc = reactive({ name: 'posh', require_sign_off: 0 })
		const wrapper = mount(AICourseSettings, {
			props: { course: { data: { name: 'posh' } } as any },
			global: {
				mocks: { __: (globalThis as any).__ },
				provide: { $user: { data: { is_moderator: false } } },
			},
		})
		await wrapper.find('[data-label="Sign-off in person"]').trigger('click')
		expect(form.resource.doc.require_sign_off).toBe(1)
		expect(form.markDirty).toHaveBeenCalled()
		expect(call).not.toHaveBeenCalled()
		expect(wrapper.text()).not.toContain('Key ideas')
	})

	const mounted = (moderator: boolean) =>
		mount(AICourseSettings, {
			props: { course: { data: { name: 'erp' } } as any },
			global: {
				mocks: { __: (globalThis as any).__ },
				provide: { $user: { data: { is_moderator: moderator } } },
			},
		})

	it('let a moderator choose a practice workspace, then how Lumi uses it', async () => {
		form.resource.doc = reactive({ name: 'erp', practice_workspace: null })
		const wrapper = mounted(true)
		const kinds = '[data-label="Practice in Lumi\'s lessons"]'
		// Nothing to choose until the course has a workspace.
		expect(wrapper.find(kinds).exists()).toBe(false)
		await wrapper.find('[data-label="Practice workspace"]').trigger('click')
		expect(form.resource.doc.practice_workspace).toBe('ERPNext')
		expect((wrapper.find(kinds).element as HTMLSelectElement).value).toBe(
			'Hands-on and quick exercises'
		)
		await wrapper.find(kinds).setValue('Hands-on tasks only')
		expect(form.resource.doc.practice_exercises).toBe('Hands-on tasks only')
		expect(call).not.toHaveBeenCalled()
	})

	it('show no practice settings to someone who cannot set up a workspace', () => {
		form.resource.doc = reactive({ name: 'erp', practice_workspace: 'ERPNext' })
		expect(mounted(false).find('[data-label="Practice workspace"]').exists()).toBe(false)
	})
})
