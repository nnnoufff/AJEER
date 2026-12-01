// Member 3 — matches contracts/ajeer_contracts/decision.py
import { config, postJson } from './config.js'

export const decide = (body) => postJson(`${config.decision}/decide`, body)
export const estimate = (body) => postJson(`${config.decision}/estimate`, body)
export const calcFees = (body) => postJson(`${config.decision}/fees`, body)
