<template>
	<CourseForm :course="course">
		<template v-if="doc">
			<!-- A practice workspace is set up by a moderator, so only they choose one. -->
			<SettingsGroup
				v-if="user.data?.is_moderator"
				:title="__('Practice')"
				icon="lucide-app-window"
			>
				<SettingLink
					doctype="LMS Practice Workspace"
					:label="__('Practice workspace')"
					:summary="__('Where learners do hands-on tasks')"
					:placeholder="__('None')"
					:modelValue="doc.practice_workspace"
					@update:modelValue="
						(value) => set('practice_workspace', value || null)
					"
				/>
				<SettingField
					v-if="doc.practice_workspace"
					type="select"
					:label="__('Practice in Lumi\'s lessons')"
					:summary="PRACTICE_SUMMARY[practice]"
					:options="PRACTICE.map((value) => ({ label: __(value), value }))"
					:modelValue="practice"
					@update:modelValue="(value) => set('practice_exercises', value)"
				/>
			</SettingsGroup>
			<SettingsGroup :title="__('Passing')" icon="lucide-target">
				<SettingSwitch
					:label="__('Passing percentage')"
					:summary="__('Average of the role-plays and quiz')"
					:modelValue="Boolean(doc.require_passing_score)"
					@update:modelValue="(on: boolean) => set('require_passing_score', on ? 1 : 0)"
				/>
				<SettingRow
					v-if="doc.require_passing_score"
					:label="__('At least')"
					:summary="__('Out of 100')"
				>
					<template #control>
						<FormControl
							type="number"
							variant="outline"
							class="w-full sm:w-24"
							:aria-label="__('Passing percentage')"
							:min="1"
							:max="100"
							:modelValue="doc.passing_score"
							@change="(e: Event) => set('passing_score', Number((e.target as HTMLInputElement).value))"
						/>
					</template>
				</SettingRow>
				<SettingSwitch
					:label="__('Confirm they understood')"
					:summary="__('They agree to a short statement')"
					:modelValue="Boolean(doc.require_acknowledgement)"
					@update:modelValue="(on: boolean) => set('require_acknowledgement', on ? 1 : 0)"
				/>
				<SettingField
					v-if="doc.require_acknowledgement"
					type="textarea"
					:label="__('What they agree to')"
					:modelValue="doc.acknowledgement_text"
					@change="(e: Event) => set('acknowledgement_text', (e.target as HTMLTextAreaElement).value)"
				/>
				<SettingSwitch
					:label="__('Sign-off in person')"
					:summary="__('Someone checks it with them')"
					:modelValue="Boolean(doc.require_sign_off)"
					@update:modelValue="(on: boolean) => set('require_sign_off', on ? 1 : 0)"
				/>
			</SettingsGroup>
		</template>
	</CourseForm>
</template>

<script setup lang="ts">
import { computed, inject } from 'vue'
import CourseForm from '@/pages/Courses/CourseForm.vue'
import SettingsGroup from '@/components/InlineEdit/SettingsGroup.vue'
import SettingRow from '@/components/InlineEdit/SettingRow.vue'
import SettingSwitch from '@/components/InlineEdit/SettingSwitch.vue'
import SettingField from '@/components/InlineEdit/SettingField.vue'
import SettingLink from '@/components/InlineEdit/SettingLink.vue'
import { FormControl } from 'frappe-ui'
import { injectCourseForm } from '@/composables/useRecordForm'
import type { CourseDetails, Resource, SessionUser } from '@/types'

/** Settings of a course built with AI: develop's course settings, then the AI's own. They change
 * the course form's copy, so they save with its Save button like the settings above them. */
defineProps<{ course: Resource<CourseDetails | null> }>()

const form = injectCourseForm()
const user = inject<SessionUser>('$user')!

// The options of LMS Course.practice_exercises, the default first, and what each one means.
const PRACTICE = [
	'Hands-on and quick exercises',
	'Hands-on tasks only',
	'Quick exercises only',
]
const PRACTICE_SUMMARY: Record<string, string> = {
	[PRACTICE[0]]: __('Hands-on where an idea allows it'),
	[PRACTICE[1]]: __('Every exercise is a hands-on task'),
	[PRACTICE[2]]: __('Lumi does not use the workspace'),
}
const doc = computed(
	() => form?.resource.doc as Record<string, any> | null | undefined
)

// A course that never chose, or holds a value that is no longer an option, shows the default.
const practice = computed(() =>
	PRACTICE.includes(doc.value?.practice_exercises)
		? doc.value?.practice_exercises
		: PRACTICE[0]
)

const set = (field: string, value: unknown) => {
	if (!doc.value) return
	doc.value[field] = value
	form?.markDirty()
}
</script>
