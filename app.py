from fastapi import FastAPI, HTTPException,Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field, computed_field
from typing import Literal, Annotated, Optional
from rates_data import Rates_Chat



app= FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

SumInssured = Literal[500000, 600000, 700000, 800000, 900000, 1000000, 1500000, 2000000]

tier_1_cities = ["Mumbai", "Delhi", "Bangalore", "Chennai", "Kolkata", "Hyderabad", "Pune"]
tier_2_cities = [
    "Jaipur", "Chandigarh", "Indore", "Lucknow", "Patna", "Ranchi", "Visakhapatnam", "Coimbatore",
    "Bhopal", "Nagpur", "Vadodara", "Surat", "Rajkot", "Jodhpur", "Raipur", "Amritsar", "Varanasi",
    "Agra", "Dehradun", "Mysore", "Jabalpur", "Guwahati", "Thiruvananthapuram", "Ludhiana", "Nashik",
    "Allahabad", "Udaipur", "Aurangabad", "Hubli", "Belgaum", "Salem", "Vijayawada", "Tiruchirappalli",
    "Bhavnagar", "Gwalior", "Dhanbad", "Bareilly", "Aligarh", "Gaya", "Kozhikode", "Warangal",
    "Kolhapur", "Bilaspur", "Jalandhar", "Noida", "Guntur", "Asansol", "Siliguri"
]

occupation_risk_high= ["Construction", "Mining", "Oil and Gas", "Aviation", "Firefighting", "Military Combat", "Law Enforcement", "Emergency Medical Services", "Logging and Forestry", "Fishing and Hunting"]
occupation_risk_medium= ["Manufacturing", "Transportation", "Healthcare", "Education", "Retail", "Hospitality", "Agriculture", "Telecommunications", "Utilities", "Public Administration"]
occupation_risk_low= ["Information Technology", "Finance and Banking", "Legal Services", "Consulting", "Research and Development", "Media and Entertainment", "Real Estate", "Marketing and Advertising", "Design and Creative Arts", "Non-Profit and Social Services"]

class Userdetails(BaseModel):
    sum_inssured: SumInssured
    eldest_member_age: Annotated[int, Field(..., gt=18, lt=120, description= "Age of Eldest Member in the Family")]
    num_adults: Annotated[int, Field(..., ge=1, le=2, description="Number of Adults")]
    num_children: Annotated[int, Field(..., ge=0, lt=4, description= "Number of childern")]
    weight: Annotated[float, Field(..., gt=0, description= "Weight of User")]
    height: Annotated[float, Field(..., gt=0, lt= 2.5, description="Height of User")]
    income_lpa: Annotated[float, Field(..., gt=0, description="Annual Income in LPA" )]
    smoker: Annotated[bool, Field(..., description="Is User a Smoker?")]
    city: Annotated[str, Field(..., description= "City of Residence")]
    occupation: Annotated[str, Field(..., description= 'occupation of User')]


    @computed_field
    @property
    def member_count(self) -> str:
        if self.num_children == 0:
            return f"{self.num_adults}A"
        return f"{self.num_adults}A + {self.num_children}C"


    @computed_field
    @property
    def bmi(self) ->float:
        return round(self.weight/(self.height**2), 2)


    @computed_field
    @property
    def age_group(self) -> str:
        if self.eldest_member_age<=40:
            return "0-40"
        elif self.eldest_member_age<60:
            return "41-60"
        return "61-70"


#@app.post('/predict')              
def calculate_quote(data: Userdetails):
    try: 
        chat_rate= Rates_Chat[data.sum_inssured][data.age_group][data.member_count]
    except KeyError:
        raise HTTPException(status_code=400, detail="Invalid Combination of data Provided.")  

    #Substracting the preadded gst from premium to get basepremium
    base_premium= round(chat_rate / 1.18,2)  

    #Calculating the risk factor based on bmi, smoker status, and occupation 

    risk_factor={}

    #BMI Risk
    if data.bmi>=30:
        risk_factor['bmi_obesity']= 0.20
    elif data.bmi>=25 or data.bmi<18.5:
        risk_factor['bmi_overweight_underweight_risk']= 0.10

    #Smoker Risk
    if data.smoker:
        risk_factor['smoker_risk']= 0.15

    #City Risk
    if data.city in tier_1_cities:
        risk_factor['city_tier_1_risk']= 0.10
    elif data.city in tier_2_cities:
        risk_factor['city_tier_2_risk']= 0.05
    else: 
        risk_factor['city_tier_3_discount']= -0.05    
    

    #Occupation Risk
    if data.occupation in occupation_risk_high:
        risk_factor['occupation_risk']= 0.15
    elif data.occupation in occupation_risk_medium:
        risk_factor['occupation_risk']= 0.10

    Total_risk=sum(risk_factor.values())
    net_premium= round(base_premium*(1+Total_risk),2)
    gst= round(net_premium*0.18,2)
    Total_premium= round(net_premium + gst,2)


    for_individual= data.num_adults ==1 and data.num_children== 0
    rider_benefits= {
        "Police_type": "Individual Policy" if for_individual else "Family Floter Policy",
        "tele_consultation": "Unlimited (All Specialities)",
        "investigations_and_doctor_cover": 15000 if for_individual else 20000,
        "preventive_health_checkup": "1 Voucher" if for_individual else "2 Vouchers",
    }

    #Afordability Check
    affordability= round((Total_premium/ data.income_lpa)*100,2)

    return{
        "Plan_summary":{
            "product":"Medical Insurance",
            "member_count": data.member_count,
            "age_group": data.age_group,
            "Sum_insured": data.sum_inssured,
        },

        "rider_benefit": rider_benefits,
        "risk_profile":{
            "bmi": data.bmi,
            "risk_factor_details": {k: f"{v*100:+.0f}% " for k, v in risk_factor.items()},
            "afordability_on_income": f"{affordability}%",
            
        },

        "premium_breakdown":{
            "base_premium": base_premium,
            "net_premium": net_premium,
            "gst": gst,
            "Total_premium": Total_premium
        }
    }

#get data through html file

@app.get("/", response_class=HTMLResponse)
def home_page(request: Request):
    return templates.TemplateResponse(request, "index.html",{"result": None,"error":None,"form_data":{}})

@app.post("/", response_class=HTMLResponse)
def submit_form(
    request: Request,
    sum_inssured: int = Form(...),
    eldest_member_age: int = Form(...),
    num_adults: int = Form(...),
    num_children: int = Form(...),
    weight: float = Form(...),
    height: float = Form(...),
    income_lpa: float = Form(...),
    smoker: Optional[str] = Form(None),
    city: str = Form(...),
    occupation: str = Form(...),
):
    is_smoker = smoker == "on"
    form_data = {
        "sum_inssured": sum_inssured,
        "eldest_member_age": eldest_member_age,
        "num_adults": num_adults,
        "num_children": num_children,
        "weight": weight,
        "height": height,
        "income_lpa": income_lpa,
        "smoker": is_smoker,
        "city": city,
        "occupation": occupation,
    }

    try:
        user = Userdetails(**form_data)
        result = calculate_quote(user)
        return templates.TemplateResponse(request,
            "index.html", { "result": result, "error": None, "form_data": form_data}
        )
    except Exception as e:
        return templates.TemplateResponse(request,
            "index.html", { "result": None, "error": str(e), "form_data": form_data}
        )


# 3. Original JSON API Endpoint
@app.post("/predict")
def predict_premium(data: Userdetails):
    try:
        return calculate_quote(data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))