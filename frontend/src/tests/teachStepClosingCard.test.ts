/**
 * The card that closes a lesson with Lumi promises only what really comes next. It used to say
 * "You're ready to practise" in every course, also when the next thing was another lesson.
 */
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/utils/lessonApi', () => ({ lessonApi: { prepare: vi.fn(), startTeaching: vi.fn() } }))
vi.mock('@/utils/dialogs', () => ({ createDialog: vi.fn() }))
vi.mock('@/composables/useVoice', () => ({
	preferredMode: () => 'type',
	rememberMode: vi.fn(),
	useVoice: () => ({ canListen: false }),
}))
vi.mock('@/composables/useSpeech', () => ({ warmSpeech: vi.fn() }))
vi.mock('frappe-ui', () => ({
	Button: {
		props: ['label'],
		emits: ['click'],
		template: '<button @click="$emit(\'click\')">{{ label }}</button>',
	},
	toast: { error: vi.fn() },
}))
vi.mock('@/components/InfoTip.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/AI/FlowChat.vue', () => ({
	default: { name: 'FlowChat', template: '<div class="done"><slot name="done" /></div>' },
}))
vi.mock('@/components/AI/CharacterAvatar.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/AI/KeyIdeas.vue', () => ({ default: { render: () => null } }))
vi.mock('@/components/AI/ProgressTiles.vue', () => ({ default: { render: () => null } }))

import TeachStep from '@/components/AI/steps/TeachStep.vue'

const closing = async (after: 'practice' | 'quiz' | 'lesson' | null) => {
	const wrapper = mount(TeachStep, {
		props: {
			activity: { evidence: { status: 'Recorded' }, resume: 'left-session' },
			lesson: 'lesson-1',
			ideas: [],
			after,
		},
		global: {
			mocks: { __: (globalThis as any).__ },
			provide: { $socket: { on: vi.fn(), off: vi.fn() } },
		},
	})
	await flushPromises()
	return wrapper.get('.done')
}

describe('the card that closes a lesson with Lumi', () => {
	it('offers practice when a role-play or a scenario follows', async () => {
		const card = await closing('practice')
		expect(card.text()).toContain("You're ready to practise.")
		expect(card.get('button').text()).toBe('Start practising')
	})

	it('offers the next lesson when another lesson follows', async () => {
		const card = await closing('lesson')
		expect(card.text()).toContain('The next lesson is ready.')
		expect(card.text()).not.toContain('practise')
		expect(card.get('button').text()).toBe('Next lesson')
	})

	it('offers the quiz when a quiz follows', async () => {
		const card = await closing('quiz')
		expect(card.text()).toContain('Next, a short quiz on it.')
		expect(card.get('button').text()).toBe('Start the quiz')
	})

	it('offers nothing after the last lesson', async () => {
		const card = await closing(null)
		expect(card.text()).toContain('That was the last one.')
		expect(card.find('button').exists()).toBe(false)
	})
})
