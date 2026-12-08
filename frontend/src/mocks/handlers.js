// Every API returns its fixture from contracts/fixtures when VITE_MOCK=true.
import { http, HttpResponse } from 'msw'
import { config } from '../api/config.js'

import inspect from '@fixtures/vision/inspect.json'
import compare from '@fixtures/vision/compare.json'
import upload from '@fixtures/policy/upload.json'
import terms1 from '@fixtures/policy/terms/CO-01.json'
import terms2 from '@fixtures/policy/terms/CO-02.json'
import terms3 from '@fixtures/policy/terms/CO-03.json'
import policySearch from '@fixtures/policy/search.json'
import decide from '@fixtures/decision/decide.json'
import fees from '@fixtures/decision/fees.json'
import carSearch from '@fixtures/decision/search.json'
import login from '@fixtures/gateway/login.json'
import loginOffice from '@fixtures/gateway/login_office.json'
import companies from '@fixtures/gateway/companies.json'
import cars from '@fixtures/gateway/cars.json'
import rental from '@fixtures/gateway/rental.json'
import rentals from '@fixtures/gateway/rentals.json'
import dashboard from '@fixtures/gateway/dashboard.json'
import payment from '@fixtures/gateway/payment.json'
import extension from '@fixtures/gateway/extension.json'
import photo from '@fixtures/gateway/photo.json'
import report from '@fixtures/gateway/return_report.json'
import chat from '@fixtures/gateway/chat.json'
import chatSearch from '@fixtures/gateway/chat_search.json'
import maintenance from '@fixtures/gateway/maintenance.json'
import deposit from '@fixtures/gateway/deposit.json'
import reputation from '@fixtures/gateway/reputation.json'

const TERMS = { 'CO-01': terms1, 'CO-02': terms2, 'CO-03': terms3 }
const g = config.gateway
const ok = (body) => () => HttpResponse.json(body)
const withStatus = (body, status, extra = {}) => ({ ...body, status, ...extra })
const byRole = (role) => (role === 'office' ? loginOffice : login)

export const handlers = [
  http.post(`${config.vision}/inspect`, ok(inspect)),
  http.post(`${config.vision}/compare`, ok(compare)),

  http.post(`${config.policy}/policies`, ok(upload)),
  http.get(`${config.policy}/terms/:companyId`, ({ params }) => HttpResponse.json(TERMS[params.companyId] ?? terms1)),
  http.post(`${config.policy}/search`, ok(policySearch)),

  http.post(`${config.decision}/decide`, ok(decide)),
  http.post(`${config.decision}/fees`, ok(fees)),
  http.post(`${config.decision}/search`, ok(carSearch)),

  http.post(`${g}/auth/signup`, async ({ request }) => {
    const body = await request.json()
    return HttpResponse.json({ ...byRole(body.role), name: body.name })
  }),
  http.post(`${g}/auth/login`, async ({ request }) => HttpResponse.json(byRole((await request.json()).role))),

  http.get(`${g}/companies`, ok(companies)),
  http.get(`${g}/companies/:companyId/cars`, ok(cars)),
  http.get(`${g}/companies/:companyId/terms`, ({ params }) => HttpResponse.json(TERMS[params.companyId] ?? terms1)),
  http.post(`${g}/companies/:companyId/cars`, async ({ request }) => HttpResponse.json(await request.json())),
  http.post(`${g}/cars/:carId/status`, async ({ params, request }) => {
    const car = cars.cars.find((c) => c.car_id === params.carId) ?? cars.cars[0]
    return HttpResponse.json({ ...car, status: (await request.json()).status })
  }),
  http.get(`${g}/cars/search`, ok(carSearch)),
  http.get(`${g}/companies/:companyId/dashboard`, ok(dashboard)),
  http.get(`${g}/companies/:companyId/rentals`, ({ request }) => {
    const status = new URL(request.url).searchParams.get('status')
    return HttpResponse.json({ rentals: rentals.rentals.filter((r) => !status || r.status === status) })
  }),

  http.get(`${g}/me/rentals`, ok(rentals)),
  http.post(`${g}/rentals`, ok({ ...rental, status: 'requested', tajeer_contract_no: null })),
  http.get(`${g}/rentals/:rentalId`, ok(rental)),
  http.post(`${g}/rentals/:rentalId/accept`, ok(withStatus(rental, 'contracted'))),
  http.post(`${g}/rentals/:rentalId/reject`, ok(withStatus(rental, 'rejected', { tajeer_contract_no: null }))),
  http.post(`${g}/rentals/:rentalId/cancel`, ok(withStatus(rental, 'cancelled', { tajeer_contract_no: null }))),
  http.post(`${g}/rentals/:rentalId/office-cancel`, ok(withStatus(rental, 'cancelled'))),
  http.post(`${g}/rentals/:rentalId/extensions`, async ({ request }) => {
    const { days } = await request.json()
    return HttpResponse.json({ ...extension, days, amount_sar: days * 180, breakdown: [`${days} × 180 ريال`] })
  }),
  http.get(`${g}/rentals/:rentalId/extensions`, ok({ extensions: [] })),
  http.post(`${g}/extensions/:id/approve`, ok({ ...extension, status: 'approved' })),
  http.post(`${g}/extensions/:id/reject`, ok({ ...extension, status: 'rejected' })),
  http.post(`${g}/extensions/:id/cancel`, ok({ ...extension, status: 'cancelled' })),
  http.get(`${g}/me/licence`, ok({ licence_expiry: '2029-12-31' })),
  http.post(`${g}/cars/:carId/photos`, ok(cars.cars[0])),
  // Office advice: predictive maintenance, a renter's reputation, a suggested deposit (fixtures only).
  http.get(`${g}/companies/:companyId/maintenance`, ok(maintenance)),
  http.post(`${g}/cars/:carId/service`, ok(maintenance)),
  http.get(`${g}/companies/:companyId/renters/:renterId/reputation`, ok(reputation)),
  http.get(`${g}/companies/:companyId/rentals/:rentalId/deposit`, ok(deposit)),
  http.post(`${g}/cars/:carId/photos/remove`, ok(cars.cars[0])),
  http.post(`${g}/rentals/:rentalId/pickup/acknowledge`, async ({ request }) => {
    const b = await request.json()
    return HttpResponse.json(withStatus(rental, 'active', { pickup_odometer_km: b.odometer_km, pickup_fuel_eighths: b.fuel_eighths }))
  }),
  http.post(`${g}/rentals/:rentalId/photos/:stage/:view/inspect`, ({ params }) =>
    HttpResponse.json({ ...inspect, rental_id: params.rentalId, view: params.view })),
  http.post(`${g}/rentals/:rentalId/photos`, ok(photo)),
  http.post(`${g}/rentals/:rentalId/return`, async ({ request }) => {
    const body = await request.json()
    return HttpResponse.json({ ...rental, status: 'active', odometer_km: body.odometer_km, fuel_eighths: body.fuel_eighths })
  }),
  http.post(`${g}/rentals/:rentalId/receive`, ok(report)),

  http.get(`${g}/rentals/:rentalId/report`, ok(report)),
  http.post(`${g}/reports/:reportId/damages/:damageId/review`, ok(report)),
  http.post(`${g}/reports/:reportId/approve`, ok(withStatus(report, 'awaiting_renter', { approved_by: 'U-101' }))),
  http.post(`${g}/reports/:reportId/dispute`, async ({ request }) =>
    HttpResponse.json({ ...report, status: 'disputed', approved_by: 'U-101', dispute_reason: (await request.json()).reason })),

  http.post(`${g}/payments`, async ({ request }) => {
    const body = await request.json()
    const amount = body.purpose === 'booking' ? rental.total_sar : report.renter_total_sar
    return HttpResponse.json({ ...payment, rental_id: body.rental_id, purpose: body.purpose, amount_sar: amount })
  }),
  http.post(`${g}/payments/:paymentId/refund`, ({ params }) => HttpResponse.json({ ...payment, payment_id: params.paymentId, status: 'refunded' })),

  // With VITE_AGENT_LIVE=true the chat goes to the real gateway agent: no mock for /chat.
  ...(config.liveAgent ? [] : [
    http.post(`${g}/chat`, async ({ request }) => HttpResponse.json((await request.json()).rental_id ? chat : chatSearch)),
  ]),
]
