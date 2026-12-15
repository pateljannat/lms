<template>
	<Button
		v-if="certification.data && certification.data.certificate"
		@click="downloadCertificate"
	>
		<template #prefix>
			<span class="lucide-graduation-cap size-4" />
		</template>
		{{ __('View Certificate') }}
	</Button>
	<!-- Only a button that applies: an empty box here took a gap at the end of the header's row. -->
	<Button
		v-else-if="offer === 'buy'"
		:route="{
			name: 'Billing',
			params: {
				type: 'certificate',
				name: courseName,
			},
		}"
	>
		<template #prefix>
			<span class="lucide-credit-card size-4" />
		</template>
		{{ __('Buy certificate') }}
	</Button>
	<Button
		v-else-if="offer === 'book'"
		:route="{
			name: 'CourseCertification',
			params: {
				courseName: courseName,
			},
		}"
	>
		<template #prefix>
			<span class="lucide-calendar-check size-4" />
		</template>
		{{ __('Book evaluation') }}
	</Button>
</template>
<script setup lang="ts">
import { Button, createResource } from 'frappe-ui'
import { computed, inject } from 'vue'
import type { CertificationInfo, Resource, SessionUser } from '@/types'
import { openExternal } from '@/utils/openExternal'

const user = inject<SessionUser>('$user')!

const props = defineProps<{
	courseName: string
}>()

const certification = createResource({
	url: 'lms.lms.api.get_certification_details',
	makeParams() {
		return {
			course: props.courseName,
		}
	},
	auto: user.data ? true : false,
}) as Resource<CertificationInfo | null>

// What an enrolled learner can do next for their certificate, if anything.
const offer = computed<'buy' | 'book' | null>(() => {
	const data = certification.data
	if (!data?.membership || !user.data?.is_student) return null
	if (data.paid_certificate && !data.membership.purchased_certificate)
		return 'buy'
	return data.can_book_evaluation ? 'book' : null
})

const downloadCertificate = () => {
	const cert = certification.data?.certificate
	if (!cert) return
	openExternal(
		`/api/method/frappe.utils.print_format.download_pdf?doctype=LMS+Certificate&name=${
			cert.name
		}&format=${encodeURIComponent(cert.template)}&no_letterhead=1`
	)
}
</script>
