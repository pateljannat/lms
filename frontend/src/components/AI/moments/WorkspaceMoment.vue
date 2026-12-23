<template>
	<div>
		<p class="mb-3 text-p-base text-ink-gray-9">{{ moment.prompt }}</p>
		<!-- A plain list of what the check looks at. Never bordered rows with a ring in front:
		     those read as answers to pick from. -->
		<div class="rounded-5 bg-surface-gray-1 px-3 py-2.5">
			<p class="mb-2 text-p-xs text-ink-gray-6">
				{{ __('What gets checked') }}
			</p>
			<ul class="flex flex-col gap-2">
				<li v-for="(item, i) in items" :key="i" class="flex items-start gap-2">
					<span
						class="mt-0.5 size-4 shrink-0"
						:class="itemIcon(item)"
						aria-hidden="true"
					/>
					<span class="min-w-0 flex-1">
						<span class="block text-p-sm text-ink-gray-9">{{
							item.label
						}}</span>
						<span
							v-if="item.detail || item.found"
							class="mt-0.5 block text-p-xs text-ink-gray-7"
						>
							{{ item.detail || item.found }}
						</span>
					</span>
				</li>
			</ul>
		</div>
		<ErrorMessage class="mt-3" :message="error" />
		<div
			v-if="!shown?.correct"
			class="mt-3 flex flex-wrap items-center justify-between gap-3"
		>
			<span class="text-p-xs text-ink-gray-6">{{ hint }}</span>
			<span class="ms-auto flex items-center gap-2">
				<!-- A browser that blocked the side window gets a plain link, which it never blocks. -->
				<Button
					v-if="blockedUrl"
					variant="solid"
					size="sm"
					:label="__('Open {0}').format(moment.workspace)"
					icon-right="lucide-external-link"
					:href="safeUrl(blockedUrl)"
					v-external
					@click="opened = true"
				/>
				<Button
					v-else
					:variant="opened || shown ? 'outline' : 'solid'"
					size="sm"
					:label="__('Open {0}').format(moment.workspace)"
					icon-right="lucide-external-link"
					:loading="opening"
					@click="open"
				/>
				<Button
					v-if="opened || shown"
					variant="solid"
					size="sm"
					:label="shown ? __('Check again') : __('Check my work')"
					:loading="checking"
					@click="check"
				/>
			</span>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed, inject, ref, type Ref } from 'vue'
import { Button, ErrorMessage, call } from 'frappe-ui'
import { safeUrl } from '@/utils/safeUrl'
import { openLater } from '@/utils/openExternal'

type CheckItem = {
	label: string
	ok?: boolean
	found?: string | null
	detail?: string | null
}

const props = defineProps<{
	moment: Record<string, any>
	result?: Record<string, any> | null
	active?: boolean
}>()
const emit = defineEmits<{ answer: [result: Record<string, unknown>] }>()

const session = inject<Ref<string | undefined>>('flowSession')
const momentId = inject<string>('momentId')

const opened = ref(false)
const opening = ref(false)
const blockedUrl = ref('')
const checking = ref(false)
const error = ref('')
// The newest check, shown at once: the saved result only follows when Lumi has read it.
const latest = ref<Record<string, any> | null>(null)
const shown = computed(() => latest.value || props.result || null)

const items = computed<CheckItem[]>(
	() => shown.value?.checks || props.moment.checks || []
)

const itemIcon = (item: CheckItem) => {
	if (!shown.value) return 'lucide-dot text-ink-gray-6'
	return item.ok
		? 'lucide-circle-check text-ink-green-6'
		: 'lucide-circle-x text-ink-amber-6'
}

const hint = computed(() => {
	if (shown.value)
		return __('Fix it in {0}, then check again').format(props.moment.workspace)
	return opened.value
		? __('Finish in {0}, then check').format(props.moment.workspace)
		: __('Opens beside this lesson')
})

const task = () => ({ session: session?.value, moment: momentId })

const open = async () => {
	// Opened in the click itself, before the address is known: a window opened after the
	// server answers is taken for a pop-up and blocked.
	const half = Math.floor(window.screen.availWidth / 2)
	const side = openLater(
		'lms-practice',
		`popup,left=${half},top=0,width=${half},height=${window.screen.availHeight}`
	)
	opening.value = true
	error.value = ''
	try {
		const url = await call('lms.lms.ai.api.open_practice', task())
		if (!side) {
			blockedUrl.value = url
			error.value = __('Your browser blocked the window. Open it again.')
			return
		}
		if (side.go(url)) opened.value = true
		else error.value = __('Could not open it.')
	} catch (e: any) {
		side?.close()
		error.value = e?.messages?.[0] || e?.message || __('Could not open it.')
	} finally {
		opening.value = false
	}
}

const check = async () => {
	checking.value = true
	error.value = ''
	try {
		const result = await call('lms.lms.ai.api.check_practice', task())
		latest.value = result
		emit('answer', result)
	} catch (e: any) {
		error.value = e?.messages?.[0] || e?.message || __('Could not check it.')
	} finally {
		checking.value = false
	}
}
</script>
