from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from marshmallow import Schema, fields, ValidationError
import os

app = Flask(__name__)
CORS(app)

# Use `DATABASE_URL` environment variable for production (e.g. mssql+pyodbc://...)
# Fallback to sqlite for quick local testing
db_uri = os.getenv('DATABASE_URL') or os.getenv('SQLALCHEMY_DATABASE_URI') or 'sqlite:///test2.db'
app.config['SQLALCHEMY_DATABASE_URI'] = db_uri
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

## Table definitions
class TB_DATA_WO(db.Model):
    __tablename__ = 'TB_DATA_WO'
    AGREEMENT_NO = db.Column(db.Integer, primary_key=True, unique=True)
    OUTSTANDING_BALANCE = db.Column(db.Integer, nullable=False)
    AGE_OF_WO = db.Column(db.Integer, nullable=False)
    AUTO_TYPE_NAME = db.Column(db.String(128), nullable=False)
    COLLECTOR_CODE = db.Column(db.String(128), nullable=False)
    REPO_STATUS = db.Column(db.String(128), nullable=True)

class TB_DATA_JUDETYPE(db.Model):
    __tablename__ = 'TB_DATA_JUDETYPE'
    AGREEMENT_NO = db.Column(db.Integer, primary_key=True, unique=True)
    JUDGE_TYPE = db.Column(db.Integer, nullable=False)

class TB_CAR_CASE(db.Model):
    __tablename__ = 'TB_CAR_CASE'
    AGREEMENT_NO = db.Column(db.Integer, primary_key=True, unique=True)
    CAR_CASE_DESC = db.Column(db.String(256), nullable=False)

## Dto definitions
class DATA_ON_GROUP (Schema):
    AGREEMENT_NO = fields.Int(required=True)
    OUTSTANDING_BALANCE = fields.Int(required=True)
    JUDGE_TYPE = fields.Int()
    Group = fields.Int()
    AGE_OF_WO = fields.Int(required=True)
    AUTO_TYPE_NAME = fields.Str(required=True)

class DATA_GROUP_INCENTIVE (Schema):
    COLLECTOR_CODE = fields.Str(required=True)
    OUTSTANDING_BALANCE = fields.Int(required=True)
    JUDGE_TYPE = fields.Int()
    Group = fields.Int()
    AGE_OF_WO = fields.Int(required=True)
    AUTO_TYPE_NAME = fields.Str(required=True)
    INCENTIVE = fields.Int()

class DATA_BIG_INCANTIVE (Schema):
    Group = fields.Int()
    COLLECTOR_CODE = fields.Str(required=True)
    INCENTIVE = fields.Int()


def validate_data_on_group(wo, judge, car_case):
    if car_case and car_case.CAR_CASE_DESC != "":
        return 0

    if wo.OUTSTANDING_BALANCE >= 50000:
        if judge and (judge.JUDGE_TYPE == 1 or judge.JUDGE_TYPE == 2):
            return 3
        else:
            return 2
    else:
        return 1

def compute_incentive(wo, judge, car_case):
    if wo.REPO_STATUS != "W":
        return 0
    if wo.AUTO_TYPE_NAME == "Motorcycle":
        if wo.AGE_OF_WO <= 1:
            if wo.OUTSTANDING_BALANCE >= 30000:
                return 2500
            elif wo.OUTSTANDING_BALANCE >= 10000:
                return 2000
            else:
                return 1500
        elif wo.AGE_OF_WO <= 3:
            if wo.OUTSTANDING_BALANCE >= 30000:
                return 3000
            elif wo.OUTSTANDING_BALANCE >= 10000:
                return 2500
            else:
                return 2000
    else:
        if wo.AGE_OF_WO <= 1:
            if wo.OUTSTANDING_BALANCE >= 300000:
                return 3600
            elif wo.OUTSTANDING_BALANCE >= 100000:
                return 3100
            else:
                return 2500
        elif wo.AGE_OF_WO <= 3:
            if wo.OUTSTANDING_BALANCE >= 300000:
                return 4100
            elif wo.OUTSTANDING_BALANCE >= 100000:
                return 3600
            else:
                return 3000
    return 0



@app.route('/data', methods=['GET'])
def get_data():
    data = (
        db.session.query(TB_DATA_WO, TB_DATA_JUDETYPE, TB_CAR_CASE)
        .outerjoin(TB_DATA_JUDETYPE, TB_DATA_WO.AGREEMENT_NO == TB_DATA_JUDETYPE.AGREEMENT_NO)
        .outerjoin(TB_CAR_CASE, TB_DATA_WO.AGREEMENT_NO == TB_CAR_CASE.AGREEMENT_NO)
        .all()
    )
    # print(f"Fetched {len(data)} records from the database")
    result = []
    for wo, judge, car_case in data:
        judge_type = judge.JUDGE_TYPE if judge else None

        # Debugging output to trace the values
        # print(f"Processing AGREEMENT_NO: {wo.AGREEMENT_NO}, OUTSTANDING_BALANCE: {wo.OUTSTANDING_BALANCE}, JUDGE_TYPE: {judge_type}, CAR_CASE_DESC: {car_case_desc}")

        groupWO = validate_data_on_group(wo, judge, car_case)
        if groupWO != 0:
            result.append(DATA_ON_GROUP().dump({
                "AGREEMENT_NO": wo.AGREEMENT_NO,
                "OUTSTANDING_BALANCE": wo.OUTSTANDING_BALANCE,
                "JUDGE_TYPE": judge_type,
                "Group": groupWO,
                "AGE_OF_WO": wo.AGE_OF_WO,
                "AUTO_TYPE_NAME": wo.AUTO_TYPE_NAME,
            }))

    return jsonify(result), 200

@app.route('/data_incentive', methods=['GET'])
def get_data_incentive():
    data = (
        db.session.query(TB_DATA_WO, TB_DATA_JUDETYPE, TB_CAR_CASE)
        .outerjoin(TB_DATA_JUDETYPE, TB_DATA_WO.AGREEMENT_NO == TB_DATA_JUDETYPE.AGREEMENT_NO)
        .outerjoin(TB_CAR_CASE, TB_DATA_WO.AGREEMENT_NO == TB_CAR_CASE.AGREEMENT_NO)
        .all()
    )
    result = []
    for wo, judge, car_case in data:
        judge_type = judge.JUDGE_TYPE if judge else None

        groupWo = validate_data_on_group(wo, judge, car_case)
        if groupWo == 0:
            continue
        
        # Find COLLECTOR_CODE exist in result, if exist, then sum the INCENTIVE with the same COLLECTOR_CODE
        existing_collector = next((item for item in result if item['COLLECTOR_CODE'] == wo.COLLECTOR_CODE and item['Group'] == groupWo), None)
        if existing_collector:
            existing_collector['INCENTIVE'] += compute_incentive(wo, judge, car_case)
        else:
            result.append(DATA_GROUP_INCENTIVE().dump({
                "COLLECTOR_CODE": wo.COLLECTOR_CODE,
                "OUTSTANDING_BALANCE": wo.OUTSTANDING_BALANCE,
                "AGE_OF_WO": wo.AGE_OF_WO,
                "AUTO_TYPE_NAME": wo.AUTO_TYPE_NAME,
                "JUDGE_TYPE": judge_type,
                "CAR_CASE_DESC": car_case.CAR_CASE_DESC if car_case else None,
                "Group": groupWo,
                "INCENTIVE": compute_incentive(wo, judge, car_case)
            }))
    return jsonify(result), 200

@app.route('/all_data_incentive', methods=['GET'])
def get_all_data_incentive():
    data = (
        db.session.query(TB_DATA_WO, TB_DATA_JUDETYPE, TB_CAR_CASE)
        .outerjoin(TB_DATA_JUDETYPE, TB_DATA_WO.AGREEMENT_NO == TB_DATA_JUDETYPE.AGREEMENT_NO)
        .outerjoin(TB_CAR_CASE, TB_DATA_WO.AGREEMENT_NO == TB_CAR_CASE.AGREEMENT_NO)
        .all()
    )
    result = []
    existing_collectors = []
    group1 = None
    group2 = None
    group3 = None
    for wo, judge, car_case in data:

        groupWo = validate_data_on_group(wo, judge, car_case)
        if groupWo == 0:
            continue
        
        # Find COLLECTOR_CODE exist in result, if exist, then sum the INCENTIVE with the same COLLECTOR_CODE
        existing_collector = next((item for item in result if item['COLLECTOR_CODE'] == wo.COLLECTOR_CODE and item['Group'] == groupWo), None)
        if existing_collector:
            existing_collector['INCENTIVE'] += compute_incentive(wo, judge, car_case)
        else:
            existing_collectors.append(DATA_GROUP_INCENTIVE().dump({
                "COLLECTOR_CODE": wo.COLLECTOR_CODE,
                "OUTSTANDING_BALANCE": wo.OUTSTANDING_BALANCE,
                "AGE_OF_WO": wo.AGE_OF_WO,
                "AUTO_TYPE_NAME": wo.AUTO_TYPE_NAME,
                "JUDGE_TYPE": judge.JUDGE_TYPE if judge else None,
                "CAR_CASE_DESC": car_case.CAR_CASE_DESC if car_case else None,
                "Group": groupWo,
                "INCENTIVE": compute_incentive(wo, judge, car_case)
            }))

    for item in existing_collectors:
        if item['Group'] == 1:
            if group1 is None:
                group1 = DATA_BIG_INCANTIVE().dump({
                    "Group": 1,
                    "COLLECTOR_CODE": item['COLLECTOR_CODE'],
                    "INCENTIVE": item['INCENTIVE']
                })
            else:
                group1['INCENTIVE'] += item['INCENTIVE']
        elif item['Group'] == 2:
            if group2 is None:
                group2 = DATA_BIG_INCANTIVE().dump({
                    "Group": 2,
                    "COLLECTOR_CODE": item['COLLECTOR_CODE'],
                    "INCENTIVE": item['INCENTIVE']
                })
            else:
                group2['INCENTIVE'] += item['INCENTIVE']
        elif item['Group'] == 3:
            if group3 is None:
                group3 = DATA_BIG_INCANTIVE().dump({
                    "Group": 3,
                    "COLLECTOR_CODE": item['COLLECTOR_CODE'],
                    "INCENTIVE": item['INCENTIVE']
                })
            else:
                group3['INCENTIVE'] += item['INCENTIVE']

    result = [group for group in [group1, group2, group3] if group is not None]
    return jsonify(result), 200


@app.route("/data", methods=["POST"])
def create_data():
    json_data = request.get_json()
    if not json_data:
        return jsonify({'message': 'No input provided'}), 400
    try:
        data = TB_DATA_WO(
            AGREEMENT_NO=int(json_data['AGREEMENT_NO']),
            OUTSTANDING_BALANCE=int(json_data['OUTSTANDING_BALANCE']),
            AGE_OF_WO=int(json_data['AGE_OF_WO']),
            AUTO_TYPE_NAME=json_data['AUTO_TYPE_NAME'],
            COLLECTOR_CODE=json_data['COLLECTOR_CODE'],
            REPO_STATUS=json_data.get('REPO_STATUS')
        )
        db.session.add(data)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 400
    return jsonify({'message': 'Data created successfully'}), 201

@app.route("/tag_judetype", methods=["POST"])
def tag_judetype():
    json_data = request.get_json()
    if not json_data:
        return jsonify({'message': 'No input provided'}), 400
    try:
        # Check if the AGREEMENT_NO already exists in TB_DATA_JUDETYPE
        # If no, must return error message "AGREEMENT_NO not found in TB_DATA_WO"
        # wo_entry = TB_DATA_WO.query.filter_by(AGREEMENT_NO=json_data['AGREEMENT_NO']).first()
        # if not wo_entry:
        #     return jsonify({'message': 'AGREEMENT_NO not found in TB_DATA_WO'}), 400

        data = TB_DATA_JUDETYPE(
            AGREEMENT_NO=int(json_data['AGREEMENT_NO']),
            JUDGE_TYPE=int(json_data['JUDGE_TYPE'])
        )
        db.session.add(data)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 400

    return jsonify({'message': 'Judge type tagged successfully'}), 201

@app.route("/tag_car_case", methods=["POST"])
def tag_car_case():
    json_data = request.get_json()
    if not json_data:
        return jsonify({'message': 'No input provided'}), 400
    try:
        # Check if the AGREEMENT_NO already exists in TB_DATA_WO
        # If no, must return error message "AGREEMENT_NO not found in TB_DATA_WO"
        # wo_entry = TB_DATA_WO.query.filter_by(AGREEMENT_NO=json_data['AGREEMENT_NO']).first()
        # if not wo_entry:
        #     return jsonify({'message': 'AGREEMENT_NO not found in TB_DATA_WO'}), 400

        data = TB_CAR_CASE(
            AGREEMENT_NO=int(json_data['AGREEMENT_NO']),
            CAR_CASE_DESC=json_data['CAR_CASE_DESC']
        )
        db.session.add(data)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 400

    return jsonify({'message': 'Car case tagged successfully'}), 201


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)