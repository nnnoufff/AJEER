// Every API returns its fixture from contracts/fixtures when VITE_MOCK=true.
import { http, HttpResponse } from 'msw'
import { config } from '../api/config.js'

import inspect from '@fixtures/vision/inspect.json'
import compare from '@fixtures/vision/compare.json'
import upload from '@fixtures/policy/upload.json'
import terms from '@fixtures/policy/terms.json'
import search from '@fixtures/policy/search.json'
import decide from '@fixtures/decision/decide.json'
import estimate from '@fixtures/decision/estimate.json'
import fees from '@fixtures/decision/fees.json'
import login from '@fixtures/gateway/login.json'
import rental from '@fixtures/gateway/rental.json'
import photo from '@fixtures/gateway/photo.json'
import chat from '@fixtures/gateway/chat.json'
import cars from '@fixtures/gateway/cars.json'
import claim from '@fixtures/gateway/claim.json'

const ok = (body) => () => HttpResponse.json(body)
const withStatus = (body, status) => ok({ ...body, status })

export const handlers = [
  http.post(`${config.vision}/inspect`, ok(inspect)),
  http.post(`${config.vision}/compare`, ok(compare)),
  http.post(`${config.policy}/policies`, ok(upload)),
  http.get(`${config.policy}/terms/:companyId`, ok(terms)),
  http.post(`${config.policy}/search`, ok(search)),
  http.post(`${config.decision}/decide`, ok(decide)),
  http.post(`${config.decision}/estimate`, ok(estimate)),
  http.post(`${config.decision}/fees`, ok(fees)),
  http.post(`${config.gateway}/auth/login`, ok(login)),
  http.get(`${config.gateway}/cars`, ok(cars)),
  http.post(`${config.gateway}/rentals`, ok(withStatus(rental, 'contracted'))),
  http.get(`${config.gateway}/rentals/:rentalId`, ok(rental)),
  http.post(`${config.gateway}/rentals/:rentalId/pickup/acknowledge`, ok(withStatus(rental, 'active'))),
  http.post(`${config.gateway}/rentals/:rentalId/return`, ok(claim)),
  http.post(`${config.gateway}/rentals/:rentalId/close`, ok(withStatus(rental, 'closed'))),
  http.get(`${config.gateway}/rentals/:rentalId/claim`, ok(claim)),
  http.post(`${config.gateway}/claims/:claimId/damages/:damageId/review`, ok(claim)),
  http.post(`${config.gateway}/claims/:claimId/approve`, ok(withStatus(claim, 'staff_approved'))),
  http.post(`${config.gateway}/claims/:claimId/accept`, ok(withStatus(claim, 'closed'))),
  http.post(`${config.gateway}/claims/:claimId/dispute`, ok(withStatus(claim, 'disputed'))),
  http.post(`${config.gateway}/rentals/:rentalId/photos`, ok(photo)),
  http.post(`${config.gateway}/chat`, ok(chat)),
]
