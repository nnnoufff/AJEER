// Member 3 — matches contracts/ajeer_contracts/decision.py
// Pages normally go through the gateway (searchCars, getReport). These are for direct checks while building.
import { config, postJson } from './config.js'

export const decide = (body) => postJson(`${config.decision}/decide`, body)
export const calcFees = (body) => postJson(`${config.decision}/fees`, body)
export const search = (body) => postJson(`${config.decision}/search`, body)
