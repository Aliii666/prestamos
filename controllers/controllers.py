# -*- coding: utf-8 -*-
# from odoo import http


# class EpsBanking(http.Controller):
#     @http.route('/eps_banking/eps_banking', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/eps_banking/eps_banking/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('eps_banking.listing', {
#             'root': '/eps_banking/eps_banking',
#             'objects': http.request.env['eps_banking.eps_banking'].search([]),
#         })

#     @http.route('/eps_banking/eps_banking/objects/<model("eps_banking.eps_banking"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('eps_banking.object', {
#             'object': obj
#         })

